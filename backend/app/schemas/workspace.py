"""
Pydantic schemas for the repository workspace (Milestone 10).

These power the IDE-style workspace UI — the file explorer, the "Repository at
a Glance" overview, and the file inspector. The raw repository files are removed
after indexing, so every file-level view is derived from the persisted Qdrant
chunk store; content served here is therefore the *indexed* portion of a file,
with explicit line ranges so the UI can mark any un-indexed gaps honestly.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class RepositoryOverview(BaseModel):
    """Aggregate stats + backend info for the 'Repository at a Glance' panel."""

    id: str
    name: str
    status: str
    source_type: str
    source_url: str | None = None
    last_indexed: str | None = Field(
        default=None, description="ISO timestamp of the last successful index (updated_at)."
    )

    total_files: int = 0
    total_chunks: int = 0
    total_size_bytes: int = 0
    primary_language: str | None = None
    languages: dict[str, int] = Field(
        default_factory=dict, description="Language -> file count."
    )
    summary: str | None = None

    embedding_backend: str = ""
    embedding_model: str = ""


class FileNode(BaseModel):
    """A single indexed file in the explorer tree (flat; the UI nests by path)."""

    path: str = Field(description="Repo-relative path, POSIX separators.")
    language: str | None = None
    category: str = "source"
    chunk_count: int = 0
    indexed_lines: int = Field(
        default=0, description="Total lines covered by this file's indexed chunks."
    )


class RepositoryTree(BaseModel):
    """Flat list of every indexed file, plus the total for convenience."""

    files: list[FileNode] = Field(default_factory=list)
    total: int = 0


class LineRange(BaseModel):
    """An inclusive [start, end] line range that was indexed for a file."""

    start: int
    end: int


class FileContent(BaseModel):
    """
    Reconstructed content for a single file.

    ``content`` is the file's indexed chunks stitched together in line order.
    ``ranges`` lists the line spans that are actually present; any line number
    not covered by a range is an un-indexed gap the UI renders as a marker.
    """

    path: str
    language: str | None = None
    category: str = "source"
    content: str = ""
    ranges: list[LineRange] = Field(default_factory=list)
    chunk_count: int = 0
                                                                                
    complete: bool = False
