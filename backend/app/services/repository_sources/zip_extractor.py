"""
ZipExtractor — materializes an uploaded ZIP file into a local workspace.
"""

import logging
import shutil
import tempfile
import zipfile
from pathlib import Path

from app.core.config import settings
from app.services.repository_sources.base import (
    RepositorySource,
    RepositorySourceError,
    WorkspaceResult,
)

logger = logging.getLogger(__name__)

                                                                        
                                                                                  
_SKIP_DIR_NAMES = {
    ".git",
    ".github",
    ".gitlab",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "env",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    "dist",
    "build",
    "out",
    "target",
    "coverage",
    ".cache",
    ".next",
    ".nuxt",
    ".turbo",
    ".idea",
    ".vscode",
    "vendor",
    "__generated__",
    "generated",
    "migrations",
    ".vercel",
    ".netlify",
}

                                                                        
                                                                    
                                                                     
_MAX_UNCOMPRESSED_RATIO = 100
_MAX_UNCOMPRESSED_MB = 1024


class ZipExtractor(RepositorySource):
    """
    Extracts an uploaded ZIP archive into a temporary workspace directory.

    Responsibilities:
      - Validate the file is a real ZIP (not just a `.zip` extension)
      - Guard against zip-slip / path traversal during extraction
      - Guard against zip-bomb style decompression
      - Skip VCS/dependency/build directories during extraction
    """

    def prepare_workspace(self, reference: str) -> WorkspaceResult:
        """
        Args:
            reference: filesystem path to the uploaded ZIP file.
        """
        zip_path = Path(reference)
        if not zip_path.is_file():
            raise RepositorySourceError(
                f"Uploaded ZIP file not found at '{reference}'.", status_code=400
            )

        if not zipfile.is_zipfile(zip_path):
            raise RepositorySourceError(
                "The uploaded file is not a valid ZIP archive.", status_code=400
            )

        workspace_root = Path(tempfile.mkdtemp(prefix="codeatlas_zip_"))
        extract_root = workspace_root / "repo"
        extract_root.mkdir(parents=True, exist_ok=True)

        try:
            with zipfile.ZipFile(zip_path) as archive:
                self._check_uncompressed_size(archive)
                detected_name = self._extract_safely(archive, extract_root)
        except zipfile.BadZipFile as exc:
            shutil.rmtree(workspace_root, ignore_errors=True)
            raise RepositorySourceError(
                "The uploaded file is corrupted or not a valid ZIP archive.",
                status_code=400,
            ) from exc
        except RepositorySourceError:
            shutil.rmtree(workspace_root, ignore_errors=True)
            raise
        except OSError as exc:
            shutil.rmtree(workspace_root, ignore_errors=True)
            raise RepositorySourceError(
                "Failed to extract the uploaded ZIP archive.", status_code=500
            ) from exc

                                                                           
                                                                           
                                                                  
        workspace_path = self._unwrap_single_root(extract_root)

        return WorkspaceResult(workspace_path=workspace_path, detected_name=detected_name)

    def cleanup(self, workspace_path: Path) -> None:
                                                                            
                                                                         
                                                                      
        target = workspace_path
                                                                          
        for parent in [workspace_path, *workspace_path.parents]:
            if parent.name.startswith("codeatlas_zip_"):
                target = parent
                break
        shutil.rmtree(target, ignore_errors=True)

                                                                        
             
                                                                        

    def _check_uncompressed_size(self, archive: zipfile.ZipFile) -> None:
        """Reject archives whose uncompressed contents would be absurdly large."""
        total_uncompressed = sum(info.file_size for info in archive.infolist())
        max_bytes = _MAX_UNCOMPRESSED_MB * 1024 * 1024
        if total_uncompressed > max_bytes:
            raise RepositorySourceError(
                f"Archive contents exceed the maximum allowed uncompressed size "
                f"of {_MAX_UNCOMPRESSED_MB}MB.",
                status_code=400,
            )

        total_compressed = sum(info.compress_size for info in archive.infolist()) or 1
        ratio = total_uncompressed / total_compressed
        if ratio > _MAX_UNCOMPRESSED_RATIO:
            raise RepositorySourceError(
                "Archive was rejected as a suspected zip bomb (compression ratio "
                "too high).",
                status_code=400,
            )

    def _extract_safely(self, archive: zipfile.ZipFile, dest_root: Path) -> str:
        """
        Extract every member of `archive` into `dest_root`, guarding against
        zip-slip (path traversal via `../` or absolute paths) and symlinks
        that could point outside the workspace.

        Returns a best-effort "detected name" for the archive (its first
        top-level path segment, or the zip filename's stem as a fallback).
        """
        dest_root = dest_root.resolve()
        detected_name: str | None = None
        extracted_any = False

        for member in archive.infolist():
            member_path = Path(member.filename)

                                                                        
                                                                         
                                                          
            if member_path.is_absolute() or ".." in member_path.parts:
                raise RepositorySourceError(
                    f"Archive contains an unsafe path ('{member.filename}') and was "
                    "rejected.",
                    status_code=400,
                )

            if not member.filename or member.filename.startswith(("/", "\\")):
                raise RepositorySourceError(
                    f"Archive contains an unsafe path ('{member.filename}') and was "
                    "rejected.",
                    status_code=400,
                )

            parts = member_path.parts
            if not parts:
                continue

            if detected_name is None:
                detected_name = parts[0]

                                                                         
            if any(part in _SKIP_DIR_NAMES for part in parts):
                continue

            target_path = (dest_root / member_path).resolve()

                                                                             
            if dest_root not in target_path.parents and target_path != dest_root:
                raise RepositorySourceError(
                    f"Archive contains an unsafe path ('{member.filename}') and was "
                    "rejected.",
                    status_code=400,
                )

            if member.is_dir():
                target_path.mkdir(parents=True, exist_ok=True)
                continue

            target_path.parent.mkdir(parents=True, exist_ok=True)

                                                                           
                                                                            
                                                                   
                                                              
            with archive.open(member) as source, open(target_path, "wb") as dest:
                shutil.copyfileobj(source, dest)
            extracted_any = True

        if not extracted_any:
            raise RepositorySourceError(
                "Archive did not contain any usable files after filtering "
                "VCS/dependency/build directories.",
                status_code=400,
            )

        return detected_name or "repository"

    def _unwrap_single_root(self, extract_root: Path) -> Path:
        """
        If `extract_root` contains exactly one entry and it's a directory,
        treat that as the real workspace root (common for GitHub's "Download
        ZIP" output, which wraps everything in `{repo}-{branch}/`).
        """
        entries = list(extract_root.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            return entries[0]
        return extract_root
