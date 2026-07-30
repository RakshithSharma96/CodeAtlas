"""create users, repositories, repository_metadata tables

Revision ID: 674e55594d66
Revises:
Create Date: 2026-07-02 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

                                        
revision: str = "674e55594d66"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


                                                                         
                                                                        
                                                                           
                                                                      
                                                                 
repository_status_enum = postgresql.ENUM(
    "pending",
    "extracting",
    "parsing",
    "embedding",
    "ready",
    "failed",
    name="repository_status",
    create_type=False,
)

repository_source_type_enum = postgresql.ENUM(
    "zip_upload",
    "github_url",
    name="repository_source_type",
    create_type=False,
)


def upgrade() -> None:
                                                                                      
    postgresql.ENUM(
        "pending", "extracting", "parsing", "embedding", "ready", "failed",
        name="repository_status",
    ).create(op.get_bind(), checkfirst=True)

    postgresql.ENUM(
        "zip_upload", "github_url",
        name="repository_source_type",
    ).create(op.get_bind(), checkfirst=True)

                   
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

                          
    op.create_table(
        "repositories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "source_type",
            repository_source_type_enum,
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("storage_path", sa.String(length=1000), nullable=False),
        sa.Column(
            "status",
            repository_status_enum,
            nullable=False,
            server_default="pending",
        ),
        sa.Column("status_message", sa.Text(), nullable=True),
        sa.Column("qdrant_collection_name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_repositories_owner_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_repositories"),
    )
    op.create_index("ix_repositories_owner_id", "repositories", ["owner_id"], unique=False)

                                 
    op.create_table(
        "repository_metadata",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("total_files", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_chunks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("primary_language", sa.String(length=100), nullable=True),
        sa.Column("languages_breakdown", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.id"],
            name="fk_repository_metadata_repository_id_repositories",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_repository_metadata"),
        sa.UniqueConstraint("repository_id", name="uq_repository_metadata_repository_id"),
    )


def downgrade() -> None:
    op.drop_table("repository_metadata")
    op.drop_index("ix_repositories_owner_id", table_name="repositories")
    op.drop_table("repositories")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    postgresql.ENUM(name="repository_status").drop(op.get_bind(), checkfirst=True)
    postgresql.ENUM(name="repository_source_type").drop(op.get_bind(), checkfirst=True)