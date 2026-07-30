"""
RepositoryService — application layer wiring the repository API routes to
the existing services (RepositoryValidator, ZipExtractor, GitHubImportService,
RepositoryIndexer).

Design notes:
  - Indexing runs in a FastAPI BackgroundTasks job so upload/import requests
    return immediately with the Repository.id (status PENDING), and the
    frontend polls GET /repositories/{id} for progress.
  - Background tasks cannot reuse the request's DB session (it's closed
    when the request finishes), so each background job opens its own
    short-lived SessionLocal().
  - Uploaded ZIP bytes must be persisted to disk before the request returns
    (the UploadFile stream is gone once the request completes), so
    create_from_zip_upload saves it under settings.UPLOAD_STORAGE_DIR before
    scheduling the background job, which cleans that file up itself once
    indexing finishes (success or failure).
  - Every read/write is scoped by owner_id at this layer - routes never
    query Repository directly.

Milestone 7:
  - include_tests and include_docs are threaded from the API payload through
    the background task into RepositoryIndexer.index(), which passes them to
    IndexingFilter.
  - Debug [PROBE] instrumentation has been removed.
"""

import logging
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.repository import Repository, RepositoryStatus, RepositoryMetadata
from app.models.user import User
from app.services.qdrant_service import QdrantService
from app.services.repository_indexer import RepositoryIndexer
from app.services.repository_sources.base import RepositorySourceError
from app.services.repository_sources.github_import_service import GitHubImportService
from app.services.repository_sources.zip_extractor import ZipExtractor
from app.services.repository_validator import RepositoryValidationError, RepositoryValidator

logger = logging.getLogger(__name__)


class RepositoryServiceError(Exception):
    """Raised for repository-service failures with a user-safe message."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _upload_dir() -> Path:
    upload_dir = Path(settings.UPLOAD_STORAGE_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def _qdrant_collection_name(repository_id: uuid.UUID) -> str:
    return f"{settings.QDRANT_COLLECTION_NAME}_{repository_id.hex}"


def create_from_github_url(
    db: Session,
    owner_id: uuid.UUID,
    url: str,
    background_tasks: BackgroundTasks,
    *,
    include_tests: bool = False,
    include_docs: bool = False,
) -> Repository:
    """
    Validate a GitHub URL (shape + reachability), create a PENDING
    Repository row, and schedule indexing as a background task.

    Args:
        include_tests:  If True, test files/dirs are indexed.
        include_docs:   If True, files inside docs/ dirs are indexed.
                        Top-level docs (README.md, etc.) are always indexed.
    """
    validator = RepositoryValidator()
    
                                                
    user = db.query(User).filter(User.id == owner_id).first()
    github_access_token = user.github_access_token if user else None
    
    try:
        match = validator.validate_github_url(url)
        github_data = validator.check_github_reachable(match.group("owner"), match.group("repo"), github_access_token)
    except RepositoryValidationError as exc:
        raise RepositoryServiceError(exc.message, status_code=exc.status_code) from exc

    owner, repo = match.group("owner"), match.group("repo")
    normalized_url = f"https://github.com/{owner}/{repo}"

    repository = Repository(
        owner_id=owner_id,
        name=repo,
        source_type=validator.resolve_source_type(normalized_url),
        original_filename=None,
        source_url=normalized_url,
        storage_path=normalized_url,
        status=RepositoryStatus.PENDING,
        qdrant_collection_name="",                                  
    )
    db.add(repository)
    db.commit()
    db.refresh(repository)
    
    import json
    metadata = RepositoryMetadata(
        repository_id=repository.id,
        description=github_data.get("description"),
        stars=github_data.get("stars"),
        frameworks=json.dumps(github_data.get("topics", [])) if github_data.get("topics") else None
    )
    db.add(metadata)

    repository.qdrant_collection_name = _qdrant_collection_name(repository.id)
    db.add(repository)
    db.commit()
    db.refresh(repository)

    background_tasks.add_task(
        _run_github_indexing,
        repository.id,
        normalized_url,
        github_access_token=github_access_token,
        include_tests=include_tests,
        include_docs=include_docs,
    )
    return repository


def create_from_zip_upload(
    db: Session,
    owner_id: uuid.UUID,
    file: UploadFile,
    file_bytes: bytes,
    background_tasks: BackgroundTasks,
    *,
    include_tests: bool = False,
    include_docs: bool = False,
) -> Repository:
    """
    Validate an uploaded ZIP, persist it to disk, create a PENDING
    Repository row, and schedule indexing as a background task.

    Args:
        include_tests:  If True, test files/dirs are indexed.
        include_docs:   If True, files inside docs/ dirs are indexed.
    """
    validator = RepositoryValidator()
    try:
        validator.validate_zip_upload(file.filename or "", len(file_bytes))
    except RepositoryValidationError as exc:
        raise RepositoryServiceError(exc.message, status_code=exc.status_code) from exc

    repository_id = uuid.uuid4()
    saved_path = _upload_dir() / f"{repository_id.hex}.zip"
    try:
        saved_path.write_bytes(file_bytes)
    except OSError as exc:
        raise RepositoryServiceError(
            "Failed to save the uploaded file on the server.", status_code=500
        ) from exc

    display_name = Path(file.filename or "repository.zip").stem or "repository"

    repository = Repository(
        id=repository_id,
        owner_id=owner_id,
        name=display_name,
        source_type=validator.resolve_source_type(str(saved_path)),
        original_filename=file.filename,
        source_url=None,
        storage_path=str(saved_path),
        status=RepositoryStatus.PENDING,
        qdrant_collection_name=_qdrant_collection_name(repository_id),
    )
    db.add(repository)
    db.commit()
    db.refresh(repository)

    background_tasks.add_task(
        _run_zip_indexing,
        repository.id,
        str(saved_path),
        include_tests=include_tests,
        include_docs=include_docs,
    )
    return repository


def list_repositories(db: Session, owner_id: uuid.UUID) -> list[Repository]:
    from sqlalchemy.orm import joinedload
    return (
        db.query(Repository)
        .options(joinedload(Repository.repo_metadata))
        .filter(Repository.owner_id == owner_id)
        .order_by(Repository.created_at.desc())
        .all()
    )


def get_repository(db: Session, owner_id: uuid.UUID, repository_id: uuid.UUID) -> Repository:
    from sqlalchemy.orm import joinedload
    repository = (
        db.query(Repository)
        .options(joinedload(Repository.repo_metadata))
        .filter(Repository.id == repository_id, Repository.owner_id == owner_id)
        .first()
    )
    if repository is None:
        raise RepositoryServiceError("Repository not found.", status_code=404)
    return repository


def delete_repository(db: Session, owner_id: uuid.UUID, repository_id: uuid.UUID) -> None:
    repository = get_repository(db, owner_id, repository_id)

                                                                           
                                         
    try:
        QdrantService().delete_collection(repository.qdrant_collection_name)
    except Exception:                
        logger.warning(
            "Could not delete Qdrant collection %s for repository %s — "
            "Postgres record will still be removed.",
            repository.qdrant_collection_name,
            repository_id,
            exc_info=True,
        )

                                                               
    if repository.source_type.value == "zip_upload":
        saved_path = Path(repository.storage_path)
        if saved_path.is_file():
            saved_path.unlink(missing_ok=True)

    db.delete(repository)
    db.commit()


                                                                        
                              
                                                                        


def _run_github_indexing(
    repository_id: uuid.UUID,
    url: str,
    *,
    github_access_token: str | None = None,
    include_tests: bool = False,
    include_docs: bool = False,
) -> None:
    """
    Background task: index a GitHub repository.

    Passes the session *factory* (not an open session) to RepositoryIndexer so
    it can open and close short-lived sessions around each DB write, preventing
    idle-in-transaction timeouts during the slow parsing/embedding stages.
    """
    logger.info(
        "[background] Starting GitHub indexing for repository %s "
        "(url=%s include_tests=%s include_docs=%s)",
        repository_id,
        url,
        include_tests,
        include_docs,
    )
    indexer = RepositoryIndexer(SessionLocal)
    source = GitHubImportService(github_access_token=github_access_token)
    try:
        indexer.index(
            repository_id,
            source,
            url,
            include_tests=include_tests,
            include_docs=include_docs,
        )
        logger.info("[background] Finished GitHub indexing for repository %s", repository_id)
    except RepositorySourceError:
        logger.warning(
            "[background] GitHub indexing failed (RepositorySourceError) for repository %s",
            repository_id,
        )
    except NotImplementedError:
        logger.error(
            "[background] GitHub indexing hit NotImplementedError for repository %s",
            repository_id,
        )
    except Exception:                
        logger.exception(
            "[background] Unexpected error during GitHub indexing for repository %s",
            repository_id,
        )


def _run_zip_indexing(
    repository_id: uuid.UUID,
    saved_zip_path: str,
    *,
    include_tests: bool = False,
    include_docs: bool = False,
) -> None:
    """
    Background task: index a ZIP-uploaded repository.

    Passes the session *factory* (not an open session) to RepositoryIndexer so
    it can open and close short-lived sessions around each DB write, preventing
    idle-in-transaction timeouts during the slow parsing/embedding stages.
    """
    logger.info(
        "[background] Starting ZIP indexing for repository %s "
        "(path=%s include_tests=%s include_docs=%s)",
        repository_id,
        saved_zip_path,
        include_tests,
        include_docs,
    )
    indexer = RepositoryIndexer(SessionLocal)
    source = ZipExtractor()
    try:
        indexer.index(
            repository_id,
            source,
            saved_zip_path,
            include_tests=include_tests,
            include_docs=include_docs,
        )
        logger.info("[background] Finished ZIP indexing for repository %s", repository_id)
    except RepositorySourceError:
        logger.warning(
            "[background] ZIP indexing failed (RepositorySourceError) for repository %s",
            repository_id,
        )
    except NotImplementedError:
        logger.error(
            "[background] ZIP indexing hit NotImplementedError for repository %s",
            repository_id,
        )
    except Exception:                
        logger.exception(
            "[background] Unexpected error during ZIP indexing for repository %s",
            repository_id,
        )
    finally:
                                                         
        Path(saved_zip_path).unlink(missing_ok=True)
