"""
RepositoryIndexer — the SINGLE shared indexing pipeline used by both ZIP
upload and GitHub import.

    ZIP  ---\
              ---> RepositoryIndexer.index(...) --> Repository READY
    GitHub --/

Both `ZipExtractor` and `GitHubImportService` only know how to produce a
`WorkspaceResult` (a local directory of files). Everything downstream -
tree-sitter parsing, chunking, embedding generation, Qdrant indexing - lives
here, exactly once, regardless of where the code came from.

Milestone 7 changes
-------------------
- ``IndexingFilter`` is applied at parse time to skip tests, docs, binaries,
  and dependency directories before any file is opened or parsed.
- Embedding is now performed by the configured backend (FastEmbed by default,
  sentence-transformers as fallback) via ``EmbeddingService``.
- A structured **performance report** is printed to the log at the end of
  every successful indexing run.
- Per-repository ``include_tests`` and ``include_docs`` flags control whether
  optional directories are indexed.

Session lifecycle
-----------------
Long-running indexing (parsing, embedding, Qdrant upload) can take several
minutes. Keeping a single SQLAlchemy session open idle-in-transaction during
that time will cause the DB (e.g. Neon) to terminate the connection with:

    psycopg.OperationalError: terminating connection due to idle-in-transaction timeout

The fix: hold each session only for the duration of a quick DB write.

  1. Open session → set status → commit → close session.
  2. Do the slow, DB-free work (parse, embed, Qdrant).
  3. Open a FRESH session → update metadata → set READY → commit → close.

``RepositoryIndexer`` accepts a *session factory* (``SessionLocal`` from
``app.db.session``) so it can open and close short-lived sessions itself.

Correctness guarantees
----------------------
- ``_set_status`` RAISES ``RepositoryIndexingError`` if the repository row is
  not found — it must never silently no-op.
- ``index()`` verifies the row exists before starting any expensive work.
"""

import json
import logging
import math
import uuid as _uuid_module
from collections import Counter
from pathlib import Path
from typing import Callable

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models.repository import Repository, RepositoryMetadata, RepositoryStatus
from app.services.embedding_service import EmbeddedChunk, EmbeddingService
from app.services.file_classifier import build_repository_map
from app.services.indexing_filter import FilterReport, IndexingFilter
from app.services.parsing.chunker import CodeChunk, CodeChunker
from app.services.parsing.tree_sitter_parser import ParsedFile, TreeSitterParser
from app.services.qdrant_service import QdrantService
from app.services.repository_sources.base import RepositorySource, RepositorySourceError

import time

logger = logging.getLogger(__name__)


class RepositoryIndexingError(Exception):
    """Raised when any stage of the indexing pipeline fails, with a user-safe message."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class RepositoryIndexer:
    """
    Orchestrates the full indexing pipeline for a single ``Repository`` row.

    Constructor accepts a *session factory* (callable → Session) rather than
    an open session, so it can open and close short-lived sessions around each
    DB write without holding a connection open across slow pipeline stages.
    """

    def __init__(self, db_factory: Callable[[], Session]) -> None:
        self._db_factory = db_factory
        self._parser = TreeSitterParser()
        self._chunker = CodeChunker()
        self._embedding_service = EmbeddingService()
        self._qdrant_service = QdrantService()

                                                                        
                        
                                                                        

    def index(
        self,
        repository_id: _uuid_module.UUID,
        source: RepositorySource,
        reference: str,
        *,
        include_tests: bool = False,
        include_docs: bool = False,
    ) -> None:
        """
        Run the full indexing pipeline for the repository identified by
        ``repository_id``.

        Args:
            repository_id:  UUID of the ``Repository`` row.
            source:         ``RepositorySource`` impl (ZipExtractor / GitHubImportService).
            reference:      ZIP path or GitHub URL.
            include_tests:  If True, test files/dirs are indexed.
            include_docs:   If True, files inside docs/ dirs are indexed.

        On success, ``repository.status`` is set to READY. On failure,
        ``repository.status`` is set to FAILED and the exception is re-raised.
        """
        if not isinstance(repository_id, _uuid_module.UUID):
            repository_id = _uuid_module.UUID(str(repository_id))

        workspace_path: Path | None = None
        stage = "starting"

                                                    
        t_clone = t_parse = t_chunk = t_embed = t_upload = t_meta = 0.0
        filter_report: FilterReport | None = None
        embed_stats: dict = {}

        t_total_start = time.monotonic()

        try:
                                                                            
            stage = "verifying repository exists"
            self._verify_repository_exists(repository_id)

                                                                            
            stage = "cloning/extracting repository"
            self._set_status(repository_id, RepositoryStatus.EXTRACTING)
            t0 = time.monotonic()
            workspace = source.prepare_workspace(reference)
            workspace_path = workspace.workspace_path
            t_clone = time.monotonic() - t0
            logger.info(
                "✓ Extracted repository in %.1fs (repository=%s)", t_clone, repository_id
            )

                                                                            
            stage = "parsing source files"
            self._set_status(repository_id, RepositoryStatus.PARSING)
            indexing_filter = IndexingFilter(
                include_tests=include_tests,
                include_docs=include_docs,
            )
            t0 = time.monotonic()
            parsed_files, filter_report = self._parse_with_tree_sitter(
                workspace_path, indexing_filter
            )
            t_parse = time.monotonic() - t0
            logger.info(
                "✓ Parsed %d files in %.1fs\n%s",
                len(parsed_files),
                t_parse,
                filter_report.summary_line(),
            )

                                                                            
            stage = "chunking code"
            t0 = time.monotonic()
            chunks = self._chunk_code(parsed_files)
            t_chunk = time.monotonic() - t0
            logger.info("✓ Produced %d chunks in %.1fs", len(chunks), t_chunk)

                                                                            
            stage = "generating embeddings"
            self._set_status(repository_id, RepositoryStatus.EMBEDDING)

            if not chunks:
                logger.warning(
                    "No chunks produced for repository %s — nothing to embed.",
                    repository_id,
                )
                embedded_chunks = []
                embed_stats = {
                    "chunks_total": 0, "chunks_unique": 0, "chunks_deduped": 0,
                    "embed_seconds": 0.0, "chunks_per_sec": 0.0,
                    "backend": "n/a", "model": "n/a",
                }
            else:
                                             
                batch_size = max(1, __import__("app.core.config", fromlist=["settings"]).settings.EMBEDDING_BATCH_SIZE)
                total_batches = math.ceil(len(chunks) / batch_size)
                logger.info(
                    "Pre-embedding summary:\n"
                    "  Chunks generated  : %d\n"
                    "  Expected batches  : %d × %d",
                    len(chunks),
                    total_batches,
                    batch_size,
                )
                t0 = time.monotonic()
                embedded_chunks, embed_stats = self._generate_embeddings(chunks)
                t_embed = time.monotonic() - t0
                logger.info(
                    "✓ Embedded %d chunks in %.1fs (%.0f chunks/sec) backend=%s",
                    len(embedded_chunks),
                    t_embed,
                    embed_stats.get("chunks_per_sec", 0),
                    embed_stats.get("backend", "?"),
                )

                                                                            
            stage = "uploading vectors to Qdrant"
            qdrant_collection_name = self._get_qdrant_collection_name(repository_id)
            t0 = time.monotonic()
            self._index_in_qdrant(qdrant_collection_name, repository_id, embedded_chunks)
            t_upload = time.monotonic() - t0
            logger.info("✓ Uploaded vectors in %.1fs", t_upload)

                                                                            
            stage = "updating repository metadata"
            t0 = time.monotonic()
            self._update_metadata(repository_id, parsed_files, chunks)
            t_meta = time.monotonic() - t0

            self._set_status(repository_id, RepositoryStatus.READY)
            t_total = time.monotonic() - t_total_start

                                                                            
            self._print_performance_report(
                t_clone=t_clone,
                t_parse=t_parse,
                t_chunk=t_chunk,
                t_embed=t_embed,
                t_upload=t_upload,
                t_meta=t_meta,
                t_total=t_total,
                filter_report=filter_report,
                embed_stats=embed_stats,
                parsed_files=parsed_files,
                chunks=chunks,
            )
            logger.info("✓ Repository READY (repository=%s)", repository_id)

        except RepositorySourceError as exc:
            logger.error(
                "Indexing failed for repository %s during '%s': %s",
                repository_id,
                stage,
                exc.message,
            )
            self._set_status_best_effort(
                repository_id, RepositoryStatus.FAILED, message=exc.message
            )
            raise RepositoryIndexingError(exc.message, status_code=exc.status_code) from exc
        except NotImplementedError:
            logger.error(
                "Indexing failed for repository %s during '%s': pipeline step not implemented",
                repository_id,
                stage,
            )
            self._set_status_best_effort(
                repository_id,
                RepositoryStatus.FAILED,
                message="Indexing pipeline is not implemented yet.",
            )
            raise
        except Exception as exc:                
            logger.exception(
                "Indexing failed for repository %s during '%s'", repository_id, stage
            )
            self._set_status_best_effort(
                repository_id,
                RepositoryStatus.FAILED,
                message=f"Failed during {stage}: {exc}",
            )
            raise RepositoryIndexingError(
                f"Repository indexing failed during {stage}."
            ) from exc
        finally:
            if workspace_path is not None:
                source.cleanup(workspace_path)

                                                                        
                    
                                                                        

    def _parse_with_tree_sitter(
        self,
        workspace_path: Path,
        indexing_filter: IndexingFilter,
    ) -> tuple[list[ParsedFile], FilterReport]:
        return self._parser.parse_workspace(workspace_path, indexing_filter)

    def _chunk_code(self, parsed_files: list[ParsedFile]) -> list[CodeChunk]:
        return self._chunker.chunk_files(parsed_files)

    def _generate_embeddings(
        self, chunks: list[CodeChunk]
    ) -> tuple[list[EmbeddedChunk], dict]:
        return self._embedding_service.embed_chunks(chunks)

    def _index_in_qdrant(
        self,
        collection_name: str,
        repository_id: _uuid_module.UUID,
        embedded_chunks: list[EmbeddedChunk],
    ) -> None:
        self._qdrant_service.index_chunks(
            collection_name=collection_name,
            repository_id=repository_id,
            embedded_chunks=embedded_chunks,
        )

                                                                        
                        
                                                                        

    @staticmethod
    def _print_performance_report(
        *,
        t_clone: float,
        t_parse: float,
        t_chunk: float,
        t_embed: float,
        t_upload: float,
        t_meta: float,
        t_total: float,
        filter_report: FilterReport | None,
        embed_stats: dict,
        parsed_files: list[ParsedFile],
        chunks: list[CodeChunk],
    ) -> None:
        fr = filter_report
        scanned = fr.scanned if fr else len(parsed_files)
        indexed = fr.indexed if fr else len(parsed_files)
        skipped = fr.skipped if fr else 0

        unique = embed_stats.get("chunks_unique", len(chunks))
        deduped = embed_stats.get("chunks_deduped", 0)
        cps = embed_stats.get("chunks_per_sec", 0.0)
        backend = embed_stats.get("backend", "n/a")
        model = embed_stats.get("model", "n/a")

        sep = "═" * 62
        logger.info(
            "\n%s\n"
            "  INDEXING PERFORMANCE REPORT\n"
            "%s\n"
            "  Embedding backend : %-20s model=%s\n"
            "%s\n"
            "  Clone / extract   : %7.2fs\n"
            "  Parse             : %7.2fs   (%s scanned, %s indexed, %s skipped)\n"
            "  Chunk             : %7.2fs   (%s chunks → %s unique after dedup)\n"
            "  Embedding         : %7.2fs   (%.0f chunks/sec)\n"
            "  Qdrant upload     : %7.2fs\n"
            "  Metadata write    : %7.2fs\n"
            "  %-18s%7.2fs\n"
            "%s",
            sep,
            sep,
            backend,
            model,
            sep,
            t_clone,
            t_parse,
            f"{scanned:,}",
            f"{indexed:,}",
            f"{skipped:,}",
            t_chunk,
            f"{len(chunks):,}",
            f"{unique:,}",
            t_embed,
            cps,
            t_upload,
            t_meta,
            "TOTAL",
            t_total,
            sep,
        )

                                                                        
                                                         
                                                                        

    def _verify_repository_exists(self, repository_id: _uuid_module.UUID) -> None:
        """
        Confirm the repository row is visible in the DB before starting any
        expensive work. Raises ``RepositoryIndexingError`` if not found.
        """
        db = self._db_factory()
        try:
            repo = db.query(Repository).filter(Repository.id == repository_id).first()
            if repo is None:
                raise RepositoryIndexingError(
                    f"Repository {repository_id} does not exist in the database. "
                    "The row may not have been committed before the background task started.",
                    status_code=404,
                )
            logger.info(
                "✓ Repository row confirmed (id=%s status=%s)",
                repository_id,
                repo.status,
            )
        finally:
            db.close()

    def _get_qdrant_collection_name(self, repository_id: _uuid_module.UUID) -> str:
        db = self._db_factory()
        try:
            repo = db.query(Repository).filter(Repository.id == repository_id).first()
            if repo is None:
                raise RepositoryIndexingError(
                    f"Repository {repository_id} not found while fetching collection name."
                )
            return repo.qdrant_collection_name
        finally:
            db.close()

    def _update_metadata(
        self,
        repository_id: _uuid_module.UUID,
        parsed_files: list[ParsedFile],
        chunks: list[CodeChunk],
    ) -> None:
        """
        Populate/refresh ``RepositoryMetadata`` with aggregate stats.
        Uses a fresh session — never lazy-loads through ORM relationships.
        """
        from app.services.llm_service import LLMService
        language_counts = Counter(
            pf.language for pf in parsed_files if pf.language is not None
        )
        primary_language = (
            language_counts.most_common(1)[0][0] if language_counts else None
        )
        total_size_bytes = sum(
            len(pf.source_text.encode("utf-8")) for pf in parsed_files
        )

        repo_map = build_repository_map(
            [pf.relative_path for pf in parsed_files],
            primary_language=primary_language,
        )
        summary_json = json.dumps(repo_map.to_dict())
        logger.info(
            "✓ Repository map: %d files, has_readme=%s, entrypoints=%s",
            repo_map.total_files,
            repo_map.has_readme,
            repo_map.entrypoints,
        )

        db = self._db_factory()
        try:
            metadata = (
                db.query(RepositoryMetadata)
                .filter(RepositoryMetadata.repository_id == repository_id)
                .first()
            )
            if metadata is None:
                metadata = RepositoryMetadata(repository_id=repository_id)
                db.add(metadata)

            metadata.total_files = len(parsed_files)
            metadata.total_chunks = len(chunks)
            metadata.total_size_bytes = total_size_bytes
            metadata.primary_language = primary_language
            metadata.languages_breakdown = (
                json.dumps(dict(language_counts)) if language_counts else None
            )
            metadata.summary = summary_json
            
                                                                  
            if not metadata.description:
                llm = LLMService()
                prompt = (
                    "Analyze this repository structure and entrypoints, and provide a 1-sentence description "
                    "of what this repository is, followed by a JSON list of frameworks/technologies it uses.\n\n"
                    f"Language: {primary_language}\n"
                    f"Structure: {summary_json[:2000]}\n\n"
                    "Format your response exactly like this:\n"
                    "Description: <1 sentence description>\n"
                    "Frameworks: [\"Framework1\", \"Framework2\"]\n"
                    "Do not include any <think> blocks or conversational text."
                )
                try:
                    response = llm.generate_answer(prompt, system_prompt="You are a technical analyzer.", max_tokens=200)
                    desc_line = next((line for line in response.split("\\n") if line.startswith("Description:")), "")
                    fw_line = next((line for line in response.split("\\n") if line.startswith("Frameworks:")), "")
                    
                    if desc_line:
                        metadata.description = desc_line.replace("Description:", "").strip()
                    if fw_line:
                        import ast
                        fw_str = fw_line.replace("Frameworks:", "").strip()
                        try:
                            fws = ast.literal_eval(fw_str)
                            if isinstance(fws, list):
                                metadata.frameworks = json.dumps(fws)
                        except:
                            pass
                except Exception as exc:
                    logger.warning("Failed to generate AI description for repo %s: %s", repository_id, exc)

            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _set_status(
        self,
        repository_id: _uuid_module.UUID,
        status: RepositoryStatus,
        message: str | None = None,
    ) -> None:
        """
        Update repository status in a fresh, short-lived session.
        Raises ``RepositoryIndexingError`` if the row is not found.
        """
        db = self._db_factory()
        try:
            repository = (
                db.query(Repository).filter(Repository.id == repository_id).first()
            )
            if repository is None:
                raise RepositoryIndexingError(
                    f"Repository {repository_id} disappeared from the database. "
                    f"Cannot set status to '{status}'.",
                    status_code=500,
                )
            repository.status = status
            repository.status_message = message
            db.add(repository)
            db.commit()
            logger.debug("Repository %s status → %s", repository_id, status)
        except OperationalError:
            logger.warning(
                "OperationalError setting status=%s for repository %s — rolling back.",
                status,
                repository_id,
                exc_info=True,
            )
            try:
                db.rollback()
            except Exception:
                pass
            raise
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
            raise
        finally:
            db.close()

    def _set_status_best_effort(
        self,
        repository_id: _uuid_module.UUID,
        status: RepositoryStatus,
        message: str | None = None,
    ) -> None:
        """
        Best-effort status update used only inside exception handlers.
        Never raises — logs a warning if it fails so the original exception
        can propagate cleanly.
        """
        try:
            self._set_status(repository_id, status, message)
        except Exception:                
            logger.warning(
                "Could not set FAILED status for repository %s — "
                "original error will still propagate.",
                repository_id,
                exc_info=True,
            )
