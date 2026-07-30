"""
WorkspaceService — derives the IDE-style workspace views (Milestone 10) from
persisted state: the repository row, its metadata, and the Qdrant chunk store.

Raw repository files are deleted after indexing, so the chunk store is the only
durable record of a repository's files and their contents. This service turns
that flat bag of chunks into:

  * an **overview** (aggregate stats + embedding backend info),
  * a **file tree** (one entry per distinct indexed file), and
  * **file content** (a file's chunks stitched back together in line order,
    with explicit line ranges so the UI can mark un-indexed gaps).

Because reconstruction is best-effort over indexed excerpts, a file's content
here is the *indexed* portion of the file — never fabricated. Callers/UI must
present gaps honestly.
"""

from __future__ import annotations

import json
import uuid

from app.core.config import settings
from app.models.repository import Repository, RepositoryMetadata
from app.schemas.workspace import (
    FileContent,
    FileNode,
    LineRange,
    RepositoryOverview,
    RepositoryTree,
)
from app.services.file_classifier import classify_path
from app.services.qdrant_service import QdrantService, SearchResult


def build_overview(
    repository: Repository, metadata: RepositoryMetadata | None
) -> RepositoryOverview:
    """Assemble the 'Repository at a Glance' payload from DB state only."""
    languages: dict[str, int] = {}
    if metadata and metadata.languages_breakdown:
        try:
            parsed = json.loads(metadata.languages_breakdown)
            if isinstance(parsed, dict):
                languages = {str(k): int(v) for k, v in parsed.items()}
        except (json.JSONDecodeError, ValueError, TypeError):
            languages = {}

    return RepositoryOverview(
        id=str(repository.id),
        name=repository.name,
        status=repository.status.value,
        source_type=repository.source_type.value,
        source_url=repository.source_url,
        last_indexed=(
            repository.updated_at.isoformat() if repository.updated_at else None
        ),
        total_files=metadata.total_files if metadata else 0,
        total_chunks=metadata.total_chunks if metadata else 0,
        total_size_bytes=metadata.total_size_bytes if metadata else 0,
        primary_language=metadata.primary_language if metadata else None,
        languages=languages,
        summary=metadata.summary if metadata else None,
        embedding_backend=settings.EMBEDDING_BACKEND,
        embedding_model=settings.EMBEDDING_MODEL_NAME,
    )


def build_tree(repository: Repository) -> RepositoryTree:
    """Return one :class:`FileNode` per distinct indexed file, sorted by path."""
    chunks = QdrantService().scroll_repository_chunks(
        repository.qdrant_collection_name, repository.id
    )

    by_file: dict[str, list[SearchResult]] = {}
    for chunk in chunks:
        if not chunk.file_path:
            continue
        by_file.setdefault(_normalize(chunk.file_path), []).append(chunk)

    files: list[FileNode] = []
    for path, file_chunks in by_file.items():
        indexed_lines = sum(
            max(0, c.end_line - c.start_line + 1) for c in file_chunks
        )
                                                                          
        language = next((c.language for c in file_chunks if c.language), None)
        category = _category_for(path, file_chunks)
        files.append(
            FileNode(
                path=path,
                language=language,
                category=category,
                chunk_count=len(file_chunks),
                indexed_lines=indexed_lines,
            )
        )

    files.sort(key=lambda f: f.path.lower())
    return RepositoryTree(files=files, total=len(files))


def build_file_content(repository: Repository, path: str) -> FileContent | None:
    """
    Reconstruct a single file's indexed content.

    Returns ``None`` when the path has no chunks (unknown/never-indexed file).
    Chunks are stitched by absolute line number so overlapping fallback windows
    collapse cleanly and the resulting ``ranges`` describe exactly which lines
    are present.
    """
    target = _normalize(path)
    chunks = [
        c
        for c in QdrantService().scroll_repository_chunks(
            repository.qdrant_collection_name, repository.id
        )
        if _normalize(c.file_path) == target
    ]
    if not chunks:
        return None

                                                                           
                                                         
    line_map: dict[int, str] = {}
    for chunk in chunks:
        lines = chunk.text.splitlines()
        for offset, text in enumerate(lines):
            line_no = chunk.start_line + offset
            if line_no >= 1:
                line_map[line_no] = text

    if not line_map:
        return None

    ordered = sorted(line_map)
    lo, hi = ordered[0], ordered[-1]

                                                                              
                                                                            
    content_lines = [line_map.get(n, "") for n in range(lo, hi + 1)]
    content = "\n".join(content_lines)

    ranges = _contiguous_ranges(ordered)
    language = next((c.language for c in chunks if c.language), None)
    category = _category_for(target, chunks)
    complete = len(ranges) == 1 and lo == 1

    return FileContent(
        path=target,
        language=language,
        category=category,
        content=content,
        ranges=[LineRange(start=s, end=e) for s, e in ranges],
        chunk_count=len(chunks),
        complete=complete,
    )


def _contiguous_ranges(sorted_lines: list[int]) -> list[tuple[int, int]]:
    """Collapse a sorted list of line numbers into inclusive [start, end] runs."""
    ranges: list[tuple[int, int]] = []
    start = prev = sorted_lines[0]
    for line_no in sorted_lines[1:]:
        if line_no == prev + 1:
            prev = line_no
            continue
        ranges.append((start, prev))
        start = prev = line_no
    ranges.append((start, prev))
    return ranges


def _category_for(path: str, chunks: list[SearchResult]) -> str:
    """Prefer the stored category; fall back to classifying the path."""
    for chunk in chunks:
        if chunk.category:
            return chunk.category
    return classify_path(path).value


def _normalize(path: str) -> str:
    """Normalize path separators so Windows/Unix chunk paths compare equal.

    Replaces all backslashes with forward slashes, collapses consecutive
    slashes (e.g. from a double-backslash escape), and strips leading ./ or /.
    """
    import re
    normalized = path.replace("\\", "/")
    normalized = re.sub(r"/+", "/", normalized)                     
    return normalized.lstrip("./")
