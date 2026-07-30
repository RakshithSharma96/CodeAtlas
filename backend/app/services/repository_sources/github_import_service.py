"""
GitHubImportService — materializes a public GitHub repository URL into a
local workspace by cloning it.
"""

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.services.repository_sources.base import (
    RepositorySource,
    RepositorySourceError,
    WorkspaceResult,
)
from app.services.repository_validator import RepositoryValidationError, RepositoryValidator

logger = logging.getLogger(__name__)

                                                                                   
_CLONE_TIMEOUT_SECONDS = 120


class GitHubImportService(RepositorySource):
    """
    Clones a public GitHub repository into a temporary workspace directory.

    Responsibilities:
      - Validate the URL matches the expected GitHub shape
        (e.g. https://github.com/{owner}/{repo}) and is reachable/public
      - Shallow clone (`--depth=1`) into a temp directory to keep it fast
        and avoid pulling full git history
      - Reject invalid/nonexistent repositories with a clear error
      - Clean up the cloned directory after indexing completes
    """

    def __init__(self, validator: RepositoryValidator | None = None, github_access_token: str | None = None) -> None:
        self._validator = validator or RepositoryValidator()
        self._github_access_token = github_access_token

    def prepare_workspace(self, reference: str) -> WorkspaceResult:
        """
        Args:
            reference: a GitHub repository URL,
                e.g. "https://github.com/facebook/react".
        """
        try:
            match = self._validator.validate_github_url(reference)
            github_metadata = self._validator.check_github_reachable(match.group("owner"), match.group("repo"))
        except RepositoryValidationError as exc:
            raise RepositorySourceError(exc.message, status_code=exc.status_code) from exc

        owner = match.group("owner")
        repo = match.group("repo")
        
        if self._github_access_token:
            clone_url = f"https://oauth2:{self._github_access_token}@github.com/{owner}/{repo}.git"
        else:
            clone_url = f"https://github.com/{owner}/{repo}.git"

        workspace_root = Path(tempfile.mkdtemp(prefix="codeatlas_gh_"))
                                                                          
                                                                    
        clone_target = workspace_root / repo

        try:
            result = subprocess.run(
                [
                    "git",
                    "clone",
                    "--depth=1",
                    "--single-branch",
                    "--no-tags",
                    clone_url,
                    str(clone_target),
                ],
                capture_output=True,
                text=True,
                timeout=_CLONE_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            self.cleanup(workspace_root)
            raise RepositorySourceError(
                "Cloning timed out. The repository might be too large.", status_code=504
            ) from exc
        except OSError as exc:
            shutil.rmtree(workspace_root, ignore_errors=True)
            raise RepositorySourceError(
                "Unable to run git on the server. Please contact support.",
                status_code=500,
            ) from exc

        if result.returncode != 0:
            shutil.rmtree(workspace_root, ignore_errors=True)
            logger.warning(
                "git clone failed for %s/%s: %s", owner, repo, result.stderr.strip()
            )
            raise RepositorySourceError(
                f"Could not clone '{owner}/{repo}'. Confirm the repository exists "
                "and is public.",
                status_code=400,
            )

                                                                                
                                                                          
        git_dir = clone_target / ".git"
        if git_dir.exists():
            shutil.rmtree(git_dir, ignore_errors=True)

        return WorkspaceResult(workspace_path=workspace_root, detected_name=repo, github_metadata=github_metadata)

    def cleanup(self, workspace_path: Path) -> None:
        shutil.rmtree(workspace_path, ignore_errors=True)
