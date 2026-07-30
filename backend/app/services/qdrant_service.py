"""
QdrantService — creates per-repository Qdrant collections, upserts
embedded chunks into them, searches them at query time, and deletes
them when a repository is removed.

Each `Repository` gets its own collection (`repository.qdrant_collection_name`,
already assigned at repository-creation time in `repository_service.py`),
isolating one user's code from another's at the vector-store level.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass

import httpx
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.core.config import settings
from app.services.embedding_service import EmbeddedChunk
from app.services.file_classifier import classify_path

logger = logging.getLogger(__name__)

_client: QdrantClient | None = None

                                                                        
                                                                        
                                                        
_MAX_UPSERT_RETRIES = 3
_BASE_BACKOFF_SECONDS = 1.0
_RETRYABLE_EXCEPTIONS = (httpx.WriteTimeout, httpx.ReadTimeout, httpx.ConnectTimeout, httpx.TimeoutException)


def _get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY, timeout=60.0)
    return _client


@dataclass
class SearchResult:
    """A single Qdrant search hit with its payload and similarity score."""

    file_path: str
    language: str | None
    chunk_type: str
    chunk_index: int
    start_line: int
    end_line: int
    text: str
    score: float
                                                                            
                                                                              
                                                                            
                                                              
    category: str | None = None


class QdrantService:
    """Owns collection creation, point upsert, semantic search, and collection deletion."""

    def __init__(self) -> None:
        self._client = _get_client()

    def index_chunks(
        self,
        collection_name: str,
        repository_id: uuid.UUID,
        embedded_chunks: list[EmbeddedChunk],
    ) -> None:
        self._ensure_collection(collection_name)

        if not embedded_chunks:
            return

        points = [
            qmodels.PointStruct(
                id=str(uuid.uuid4()),
                vector=embedded.vector,
                payload={
                    "repository_id": str(repository_id),
                    "file_path": embedded.chunk.file_path,
                    "language": embedded.chunk.language,
                    "chunk_type": embedded.chunk.chunk_type,
                    "chunk_index": embedded.chunk.chunk_index,
                    "start_line": embedded.chunk.start_line,
                    "end_line": embedded.chunk.end_line,
                    "text": embedded.chunk.text,
                                                                         
                                                                               
                    "category": classify_path(embedded.chunk.file_path).value,
                },
            )
            for embedded in embedded_chunks
        ]

                                                                            
                                        
        batch_size = 128
        batches = [points[i : i + batch_size] for i in range(0, len(points), batch_size)]
        for batch_num, batch in enumerate(batches, start=1):
            self._upsert_batch_with_retry(collection_name, batch, batch_num, len(batches))

        logger.info("Upserted %d chunks into Qdrant collection %s", len(points), collection_name)

    def _upsert_batch_with_retry(
        self,
        collection_name: str,
        points: list[qmodels.PointStruct],
        batch_num: int,
        total_batches: int,
    ) -> None:
        """
        Upsert a single batch of points, retrying transient network timeouts
        with exponential backoff (1s, 2s, 4s) up to `_MAX_UPSERT_RETRIES`
        attempts. Re-raises the last exception once retries are exhausted so
        the caller (RepositoryIndexer) can mark the repository FAILED.
        """
        is_last_batch = batch_num == total_batches
        for attempt in range(1, _MAX_UPSERT_RETRIES + 1):
            try:
                self._client.upsert(
                    collection_name=collection_name, 
                    points=points,
                    wait=is_last_batch
                )
                return
            except _RETRYABLE_EXCEPTIONS as exc:
                if attempt >= _MAX_UPSERT_RETRIES:
                    logger.error(
                        "Qdrant upsert batch %d/%d failed after %d attempts "
                        "(collection=%s, points=%d): %s",
                        batch_num,
                        total_batches,
                        attempt,
                        collection_name,
                        len(points),
                        exc,
                    )
                    raise
                backoff_seconds = _BASE_BACKOFF_SECONDS * (2 ** (attempt - 1))
                logger.warning(
                    "Qdrant upsert batch %d/%d timed out (attempt %d/%d), "
                    "retrying in %.1fs: %s",
                    batch_num,
                    total_batches,
                    attempt,
                    _MAX_UPSERT_RETRIES,
                    backoff_seconds,
                    exc,
                )
                time.sleep(backoff_seconds)

    def search_chunks(
        self,
        collection_name: str,
        query_vector: list[float],
        top_k: int,
    ) -> list[SearchResult]:
        """
        Perform a nearest-neighbour search against ``collection_name`` and
        return the top-K most similar chunks with their full payload.

        Returns an empty list if the collection does not exist (e.g. the
        repository never finished indexing, though the route layer should
        have already checked status == READY before calling this).
        """
        if not self._client.collection_exists(collection_name):
            logger.warning("search_chunks called on non-existent collection %s", collection_name)
            return []

        hits = self._client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=top_k,
            with_payload=True,
        )

        results: list[SearchResult] = []
        for hit in hits:
            payload = hit.payload or {}
            results.append(
                SearchResult(
                    file_path=payload.get("file_path", ""),
                    language=payload.get("language"),
                    chunk_type=payload.get("chunk_type", "unknown"),
                    chunk_index=payload.get("chunk_index", 0),
                    start_line=payload.get("start_line", 0),
                    end_line=payload.get("end_line", 0),
                    text=payload.get("text", ""),
                    score=hit.score,
                    category=payload.get("category"),
                )
            )
        return results

    def scroll_repository_chunks(
        self,
        collection_name: str,
        repository_id: uuid.UUID,
        page_size: int = 256,
    ) -> list[SearchResult]:
        """
        Return **every** indexed chunk for a repository (payload only, no
        vectors), paging through the collection with ``scroll``.

        Powers the workspace file explorer and inspector (Milestone 10): the
        raw repository files are removed after indexing, so the chunk store is
        the only persistent source of file structure and content. Results are
        unordered here — callers group/sort by ``file_path``/``start_line``.

        Returns an empty list when the collection does not exist yet (repo
        still indexing or indexing failed) so the UI can render an empty state
        rather than error.
        """
        if not self._client.collection_exists(collection_name):
            logger.warning(
                "scroll_repository_chunks called on non-existent collection %s",
                collection_name,
            )
            return []

        repo_filter = qmodels.Filter(
            must=[
                qmodels.FieldCondition(
                    key="repository_id",
                    match=qmodels.MatchValue(value=str(repository_id)),
                )
            ]
        )

        results: list[SearchResult] = []
        offset = None
        while True:
            points, offset = self._client.scroll(
                collection_name=collection_name,
                scroll_filter=repo_filter,
                with_payload=True,
                with_vectors=False,
                limit=page_size,
                offset=offset,
            )
            for point in points:
                payload = point.payload or {}
                results.append(
                    SearchResult(
                        file_path=payload.get("file_path", ""),
                        language=payload.get("language"),
                        chunk_type=payload.get("chunk_type", "unknown"),
                        chunk_index=payload.get("chunk_index", 0),
                        start_line=payload.get("start_line", 0),
                        end_line=payload.get("end_line", 0),
                        text=payload.get("text", ""),
                        score=1.0,                                                    
                        category=payload.get("category"),
                    )
                )
            if offset is None:
                break
        return results

    def delete_collection(self, collection_name: str) -> None:
        """
        Delete a Qdrant collection by name.

        Raises on network/API errors so the caller can decide whether to
        propagate or treat as best-effort. Silently succeeds if the
        collection does not exist (already deleted or never created).
        """
        if not collection_name:
            return
            
        if self._client.collection_exists(collection_name):
            self._client.delete_collection(collection_name)
            logger.info("Deleted Qdrant collection %s", collection_name)
        else:
            logger.debug("delete_collection: %s not found, nothing to delete", collection_name)

    def _ensure_collection(self, collection_name: str) -> None:
        if not self._client.collection_exists(collection_name):
            self._client.create_collection(
                collection_name=collection_name,
                vectors_config=qmodels.VectorParams(
                    size=settings.EMBEDDING_DIMENSION,
                    distance=qmodels.Distance.COSINE,
                ),
            )
            logger.info("Created Qdrant collection %s", collection_name)

                                                                           
                                                                       
                                                                     
        self._ensure_payload_index(collection_name)

    def _ensure_payload_index(self, collection_name: str) -> None:
        """Create a keyword payload index on repository_id (idempotent)."""
        try:
            self._client.create_payload_index(
                collection_name=collection_name,
                field_name="repository_id",
                field_schema=qmodels.PayloadSchemaType.KEYWORD,
            )
            logger.debug("Payload index ensured for repository_id in %s", collection_name)
        except Exception as exc:                                                    
            logger.debug(
                "create_payload_index for %s: %s (may already exist)", collection_name, exc
            )

    def ensure_payload_index_for_all(self, collection_names: list[str]) -> None:
        """
        Back-fill the repository_id payload index on existing collections that
        were created before this index requirement was added. Call once at
        startup or on demand; safe to call multiple times.
        """
        for name in collection_names:
            if self._client.collection_exists(name):
                self._ensure_payload_index(name)
