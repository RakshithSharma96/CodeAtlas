"""
Repository source strategies: turn a repository "reference" (ZIP file path,
GitHub URL) into a local workspace directory, behind a shared interface.
"""

from app.services.repository_sources.base import (
    RepositorySource,
    RepositorySourceError,
    WorkspaceResult,
)
from app.services.repository_sources.github_import_service import GitHubImportService
from app.services.repository_sources.zip_extractor import ZipExtractor

__all__ = [
    "RepositorySource",
    "RepositorySourceError",
    "WorkspaceResult",
    "ZipExtractor",
    "GitHubImportService",
]
