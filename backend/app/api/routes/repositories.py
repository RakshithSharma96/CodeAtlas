"""
Repository routes: upload (ZIP), import (GitHub URL), list, get, delete, chat.

Both import routes validate the reference, create a `Repository` row with
status PENDING, and schedule indexing as a `BackgroundTasks` job so the
request returns immediately with the repository id - the frontend (or
Swagger, for manual testing) polls `GET /repositories/{id}` for status.

The chat route (`POST /repositories/{id}/chat`) requires the repository to
have status READY (indexing complete) and returns a stateless RAG answer.
"""

import json
import logging
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.repository import (
    RepositoryImportRequest,
    RepositoryListResponse,
    RepositoryResponse,
)
from app.schemas.workspace import (
    FileContent,
    RepositoryOverview,
    RepositoryTree,
)
from app.services.agents.router import AgentRouter
from app.services.chat_service import ChatServiceError
from app.services.llm_service import LLMServiceError
from app.services.repository_service import (
    RepositoryServiceError,
    create_from_github_url,
    create_from_zip_upload,
    delete_repository,
    get_repository,
    list_repositories,
)
from app.services.workspace_service import (
    build_file_content,
    build_overview,
    build_tree,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/repositories", tags=["Repositories"])


@router.post("/upload", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
async def upload_repository(
    background_tasks: BackgroundTasks,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    include_tests: bool = False,
    include_docs: bool = False,
) -> RepositoryResponse:
    """Upload a ZIP archive of a repository. Indexing runs in the background.

    Query params:
      - **include_tests** – index test files/dirs (default: false)
      - **include_docs** – index files inside docs/ dirs (default: false)
    """
    file_bytes = await file.read()
    try:
        repository = create_from_zip_upload(
            db,
            current_user.id,
            file,
            file_bytes,
            background_tasks,
            include_tests=include_tests,
            include_docs=include_docs,
        )
    except RepositoryServiceError as exc:
        logger.info("ZIP upload rejected for user %s: %s", current_user.id, exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return repository


@router.post("/import", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
def import_repository(
    payload: RepositoryImportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepositoryResponse:
    """Import a public GitHub repository by URL. Indexing runs in the background.

    Body fields:
      - **url** – public GitHub repository URL
      - **include_tests** – index test files/dirs (default: false)
      - **include_docs** – index files inside docs/ dirs (default: false)
    """
    try:
        repository = create_from_github_url(
            db,
            current_user.id,
            payload.url,
            background_tasks,
            include_tests=payload.include_tests,
            include_docs=payload.include_docs,
        )
    except RepositoryServiceError as exc:
        logger.info(
            "GitHub import rejected for user %s (%s): %s",
            current_user.id,
            payload.url,
            exc.message,
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return repository


@router.get("", response_model=RepositoryListResponse)
def list_user_repositories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepositoryListResponse:
    """List all repositories owned by the current user, newest first."""
    repositories = list_repositories(db, current_user.id)
    return RepositoryListResponse(repositories=repositories, total=len(repositories))


@router.get("/{repository_id}", response_model=RepositoryResponse)
def get_user_repository(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepositoryResponse:
    """Get a single repository's current status/details (poll this while indexing runs)."""
    try:
        return get_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/{repository_id}/overview", response_model=RepositoryOverview)
def get_repository_overview(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepositoryOverview:
    """Aggregate stats + embedding backend for the workspace overview panel."""
    try:
        repository = get_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return build_overview(repository, repository.repo_metadata)


@router.get("/{repository_id}/tree", response_model=RepositoryTree)
def get_repository_tree(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RepositoryTree:
    """List every indexed file (derived from the chunk store) for the explorer."""
    try:
        repository = get_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return build_tree(repository)


@router.get("/{repository_id}/file", response_model=FileContent)
def get_repository_file(
    repository_id: uuid.UUID,
    path: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileContent:
    """
    Reconstruct a single file's indexed content for the inspector.

    Content is the file's chunks stitched in line order; ``ranges`` describes
    which lines are actually present so the UI can mark un-indexed gaps.

    **Errors**
    - ``404`` — repository not found, or the path has no indexed chunks.
    """
    try:
        repository = get_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    content = build_file_content(repository, path)
    if content is None:
        raise HTTPException(status_code=404, detail="File not found in the index.")
    return content


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user_repository(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a repository owned by the current user."""
    try:
        delete_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/{repository_id}/chat", response_model=ChatResponse)
def chat_with_repository(
    repository_id: uuid.UUID,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    """
    Ask a natural-language question about a repository, routed to a selected AI
    agent (Milestone 9A).

    The request body's ``agent`` field selects the pipeline — ``repository``
    (default), ``knowledge``, ``hybrid``, ``tutor`` or ``generate``. This is the
    single, unified chat endpoint; the ``AgentRouter`` dispatches internally.
    Grounded agents (repository/hybrid, and generate on explicit request) require
    the repository to be ``READY``. Returns a stateless answer — no conversation
    history is persisted; each call is fully independent.

    **Errors**
    - ``400`` — repository not yet READY (only for retrieval-using agents).
    - ``401`` — missing or invalid bearer token.
    - ``404`` — repository not found or not owned by the current user.
    - ``503`` — upstream LLM (Groq) is temporarily unavailable.
    """
                                                                          
                                                                               
    try:
        repository = get_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    agent = AgentRouter().get(payload.agent)
    try:
        return agent.answer(payload.question, repository)
    except ChatServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/{repository_id}/chat/stream")
def chat_with_repository_stream(
    repository_id: uuid.UUID,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """
    Streaming variant of the chat endpoint (Milestone 8; agent-aware since 9A).

    Runs the same pipeline as ``/chat`` for the selected ``agent`` and streams
    the answer as Server-Sent Events so the frontend can render tokens as they
    arrive. No retrieval, embedding, reranking, or indexing behaviour differs
    from the non-streaming endpoint — only the LLM call streams.

    Event protocol (each line is ``data: <json>\\n\\n``):
      - ``{"type": "sources", "sources": [...]}``  — emitted once, first.
      - ``{"type": "token", "value": "..."}``      — emitted per delta.
      - ``{"type": "done"}``                        — emitted once, last.
      - ``{"type": "error", "detail": "..."}``      — emitted on failure.
    """
    try:
        repository = get_repository(db, current_user.id, repository_id)
    except RepositoryServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    agent = AgentRouter().get(payload.agent)
    try:
        sources, token_stream = agent.answer_stream(payload.question, repository)
    except ChatServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    def event_generator():
                                                                               
        sources_payload = [s.model_dump(mode="json") for s in sources]
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources_payload})}\n\n"
        try:
            for delta in token_stream:
                yield f"data: {json.dumps({'type': 'token', 'value': delta})}\n\n"
        except LLMServiceError as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': exc.message})}\n\n"
            return
        except Exception:                                                           
            logger.exception("Unexpected error while streaming chat for repo %s", repository_id)
            yield (
                "data: "
                + json.dumps({"type": "error", "detail": "The AI response was interrupted."})
                + "\n\n"
            )
            return
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",                                           
        },
    )
