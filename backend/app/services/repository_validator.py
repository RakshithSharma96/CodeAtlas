"""
RepositoryValidator — pre-flight validation for both repository sources,
run BEFORE a `RepositorySource` attempts to materialize a workspace.

Keeping validation separate from the sources themselves means the same
rules apply consistently regardless of which route the user takes, and
routes can reject bad input fast without spinning up extraction/cloning.
"""

import logging
import re

import httpx

from app.core.config import settings
from app.models.repository import RepositorySourceType

logger = logging.getLogger(__name__)

_GITHUB_URL_PATTERN = re.compile(
    r"^https://github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(\.git)?/?$"
)

                                                                             
                                                                          
                                                                           
_GITHUB_API_TIMEOUT_SECONDS = 10


class RepositoryValidationError(Exception):
    """Raised when a repository reference fails validation, with a user-safe message."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class RepositoryValidator:
    """
    Validates repository references before they reach a `RepositorySource`.

    Responsibilities:
      - `validate_zip_upload`: verify content-type, extension, and size
        against `settings.MAX_UPLOAD_SIZE_MB` before the file is saved to disk
      - `validate_github_url`: verify URL shape
      - `check_github_reachable`: confirm (via the GitHub API) that the
        repository exists and is public *before* attempting a clone
    """

    def validate_github_url(self, url: str) -> re.Match[str]:
        """
        Validate a GitHub URL's shape (does not check reachability/visibility -
        call `check_github_reachable` separately for that).

        Raises:
            RepositoryValidationError: if the URL doesn't match the expected
                `https://github.com/{owner}/{repo}` shape.
        """
        match = _GITHUB_URL_PATTERN.match(url.strip())
        if match is None:
            raise RepositoryValidationError(
                "Invalid GitHub URL. Expected format: https://github.com/{owner}/{repo}"
            )
        return match

    def check_github_reachable(self, owner: str, repo: str, github_access_token: str | None = None) -> dict:
        """
        Confirm a GitHub repository exists and is public before attempting a clone.

        Uses the unauthenticated GitHub REST API
        (`GET /repos/{owner}/{repo}`), which returns 404 for both
        nonexistent AND private repositories - GitHub does not leak the
        existence of private repos to unauthenticated callers, which is
        exactly the "public repos only" behavior this milestone wants.

        Returns:
            dict: GitHub repository metadata (description, stars, etc).

        Raises:
            RepositoryValidationError: if the repo doesn't exist, isn't
                public, or GitHub can't be reached.
        """
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        headers = {"Accept": "application/vnd.github+json"}
        if github_access_token:
            headers["Authorization"] = f"Bearer {github_access_token}"
            
        try:
            response = httpx.get(
                api_url,
                headers=headers,
                timeout=_GITHUB_API_TIMEOUT_SECONDS,
                follow_redirects=True,
            )
        except httpx.TimeoutException as exc:
            raise RepositoryValidationError(
                "Timed out reaching GitHub. Please try again.", status_code=504
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning("GitHub reachability check failed for %s/%s: %s", owner, repo, exc)
            raise RepositoryValidationError(
                "Could not reach GitHub to verify the repository. Please try again.",
                status_code=502,
            ) from exc

        if response.status_code == 404:
            raise RepositoryValidationError(
                f"Repository '{owner}/{repo}' was not found. It may not exist, or you "
                "may not have access to it."
            )
        if response.status_code == 403:
                                                                           
            raise RepositoryValidationError(
                "GitHub rate limit reached while verifying the repository. "
                "Please try again in a few minutes.",
                status_code=429,
            )
        if response.status_code != 200:
            raise RepositoryValidationError(
                f"Unexpected response from GitHub while verifying '{owner}/{repo}' "
                f"(HTTP {response.status_code}).",
                status_code=502,
            )

        data = response.json()
        if data.get("private", False):
            raise RepositoryValidationError(
                f"Repository '{owner}/{repo}' is private. Only public repositories "
                "are supported."
            )
        
        return {
            "description": data.get("description"),
            "stars": data.get("stargazers_count"),
            "topics": data.get("topics", []),
        }

    def validate_zip_upload(self, filename: str, size_bytes: int) -> None:
        """
        Args:
            filename: the uploaded file's original filename.
            size_bytes: the uploaded file's size in bytes.

        Raises:
            RepositoryValidationError: if the extension is not allowed, or
                the file is empty or exceeds `settings.MAX_UPLOAD_SIZE_MB`.
        """
        if not filename or "." not in filename:
            raise RepositoryValidationError("Uploaded file must have a valid filename.")

        allowed_extensions = {
            ext.strip().lower()
            for ext in settings.ALLOWED_UPLOAD_EXTENSIONS.split(",")
            if ext.strip()
        }
        extension = "." + filename.rsplit(".", 1)[-1].lower()
        if extension not in allowed_extensions:
            raise RepositoryValidationError(
                f"Unsupported file type '{extension}'. Allowed: "
                f"{', '.join(sorted(allowed_extensions))}"
            )

        if size_bytes <= 0:
            raise RepositoryValidationError("Uploaded file is empty.")

        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if size_bytes > max_bytes:
            raise RepositoryValidationError(
                f"File exceeds the maximum upload size of {settings.MAX_UPLOAD_SIZE_MB}MB."
            )

    def resolve_source_type(self, reference: str) -> RepositorySourceType:
        """Infer whether a reference is a GitHub URL or a ZIP file path/upload."""
        if reference.strip().lower().startswith(("http://github.com/", "https://github.com/")):
            return RepositorySourceType.GITHUB_URL
        return RepositorySourceType.ZIP_UPLOAD
