"""Pydantic schemas for repository import/list/detail endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.repository import RepositorySourceType, RepositoryStatus


class RepositoryImportRequest(BaseModel):
    """Payload for POST /repositories/import (GitHub URL import)."""

    url: str = Field(
        min_length=1,
        max_length=1000,
        description="Public GitHub repository URL, e.g. https://github.com/{owner}/{repo}",
    )
    include_tests: bool = Field(
        default=False,
        description=(
            "Index test files and directories (tests/, test/, *.test.ts, test_*.py, etc.). "
            "Off by default — tests contain duplicated logic that inflates embedding cost "
            "without improving retrieval quality for most questions."
        ),
    )
    include_docs: bool = Field(
        default=False,
        description=(
            "Index files inside documentation directories (docs/, doc/, site/, wiki/). "
            "Top-level overview files (README.md, ARCHITECTURE.md, CONTRIBUTING.md) are "
            "always indexed regardless of this flag."
        ),
    )


class RepositoryMetadataResponse(BaseModel):
    """Metadata included with the repository response."""
    model_config = ConfigDict(from_attributes=True)
    
    primary_language: str | None
    summary: str | None
    description: str | None
    stars: int | None
    frameworks: str | None

class RepositoryResponse(BaseModel):
    """Public-facing representation of a Repository row."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    source_type: RepositorySourceType
    original_filename: str | None
    source_url: str | None
    status: RepositoryStatus
    status_message: str | None
    qdrant_collection_name: str
    repo_metadata: RepositoryMetadataResponse | None = None
    created_at: datetime
    updated_at: datetime


class RepositoryListResponse(BaseModel):
    """Response for GET /repositories."""

    repositories: list[RepositoryResponse]
    total: int
