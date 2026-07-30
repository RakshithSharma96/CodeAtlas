"""Repository and RepositoryMetadata ORM models."""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.user import User
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class RepositoryStatus(str, PyEnum):
    """Lifecycle status of a repository's ingestion pipeline."""

    PENDING = "pending"
    EXTRACTING = "extracting"
    PARSING = "parsing"
    EMBEDDING = "embedding"
    READY = "ready"
    FAILED = "failed"


class RepositorySourceType(str, PyEnum):
    """Where a repository's source code came from. Both feed the same indexing pipeline."""

    ZIP_UPLOAD = "zip_upload"
    GITHUB_URL = "github_url"


class Repository(Base):
    """
    A repository uploaded (ZIP) or imported (GitHub URL) by a user.

    Ownership is enforced via `owner_id`; every query for a repository must
    be scoped to the requesting user's id at the service layer. Regardless
    of `source_type`, every repository is processed by the same
    `RepositoryIndexer` pipeline once its source is materialized into a
    local workspace.
    """

    __tablename__ = "repositories"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    source_type: Mapped[RepositorySourceType] = mapped_column(
    Enum(
        RepositorySourceType,
        values_callable=lambda enum: [e.value for e in enum],
        name="repository_source_type",
    ),
        nullable=False,
        doc="Whether this repository came from a ZIP upload or a GitHub URL import",
    )
    original_filename: Mapped[str | None] = mapped_column(
        String(500), nullable=True, doc="Set for ZIP_UPLOAD sources"
    )
    source_url: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
        doc="Set for GITHUB_URL sources, e.g. https://github.com/org/repo",
    )
    storage_path: Mapped[str] = mapped_column(
        String(1000), nullable=False, doc="Path/key where extracted repo files are stored"
    )

    status: Mapped[RepositoryStatus] = mapped_column(
    Enum(
        RepositoryStatus,
        values_callable=lambda enum: [e.value for e in enum],
        name="repository_status",
    ),
    default=RepositoryStatus.PENDING,
    nullable=False,
    )
    status_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    qdrant_collection_name: Mapped[str] = mapped_column(String(255), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    owner: Mapped["User"] = relationship("User", back_populates="repositories")
    repo_metadata: Mapped["RepositoryMetadata"] = relationship(
        "RepositoryMetadata",
        back_populates="repository",
        uselist=False,
        cascade="all, delete-orphan",
    )


class RepositoryMetadata(Base):
    """
    Aggregate statistics/metadata computed for a repository during ingestion.

    One-to-one with Repository. Does NOT store chat history, conversations,
    or LLM responses per project constraints.
    """

    __tablename__ = "repository_metadata"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    total_files: Mapped[int] = mapped_column(Integer, default=0)
    total_chunks: Mapped[int] = mapped_column(Integer, default=0)
    total_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    primary_language: Mapped[str | None] = mapped_column(String(100), nullable=True)
    languages_breakdown: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="JSON-encoded dict of language -> file count"
    )
    summary: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="AI-generated high-level repository summary"
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="GitHub description or AI summary"
    )
    stars: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="GitHub stars (if applicable)"
    )
    frameworks: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="JSON-encoded list of identified frameworks"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    repository: Mapped["Repository"] = relationship(
        "Repository", back_populates="repo_metadata"
    )
