"""
ORM models package.

Import every model here so Alembic's autogenerate (via `Base.metadata`)
can discover all tables, and so other modules can import from
`app.models` directly.
"""

from app.models.repository import Repository, RepositoryMetadata, RepositoryStatus
from app.models.user import User

__all__ = [
    "User",
    "Repository",
    "RepositoryMetadata",
    "RepositoryStatus",
]
