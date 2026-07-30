"""
Shared interface for repository "sources" — anything that can materialize a
repository's source code into a local temporary workspace directory.

`ZipExtractor` and `GitHubImportService` are the two concrete implementations.
Both are consumed identically by `RepositoryIndexer`, which doesn't know or
care where the code came from - this is what lets ZIP upload and GitHub
import share one indexing pipeline instead of duplicating it.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass
class WorkspaceResult:
    """
    Result of materializing a repository source into a local workspace.

    `workspace_path` is a temporary directory containing the repository's
    files, ready for tree-sitter parsing. Callers are responsible for
    cleanup via `RepositorySource.cleanup(workspace_path)` once indexing
    finishes (success or failure).
    """

    workspace_path: Path
    detected_name: str
    github_metadata: dict | None = None


class RepositorySource(ABC):
    """
    Abstract strategy for turning a repository "reference" (a ZIP file, a
    GitHub URL, ...) into a local directory of source files.

    Implementations must NOT perform any parsing, chunking, embedding, or
    Qdrant indexing themselves — that is the sole responsibility of
    `RepositoryIndexer`. A `RepositorySource`'s only job is: produce a
    workspace directory, and clean it up afterward.
    """

    @abstractmethod
    def prepare_workspace(self, reference: str) -> WorkspaceResult:
        """
        Materialize the repository into a local temporary workspace.

        Args:
            reference: For `ZipExtractor`, a path to the uploaded ZIP file.
                For `GitHubImportService`, a GitHub repository URL.

        Returns:
            WorkspaceResult pointing at the local workspace directory.

        Raises:
            RepositorySourceError: if the source cannot be materialized
                (invalid ZIP, unreachable/private/invalid GitHub repo, etc).
        """
        raise NotImplementedError

    @abstractmethod
    def cleanup(self, workspace_path: Path) -> None:
        """Remove the temporary workspace directory and any intermediate files."""
        raise NotImplementedError


class RepositorySourceError(Exception):
    """Raised when a repository source cannot be validated or materialized."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)
