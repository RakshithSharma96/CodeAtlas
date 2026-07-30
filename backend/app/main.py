"""
AI Codebase Assistant - FastAPI application entry point.

Run locally with:
    uvicorn app.main:app --reload
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import auth, repositories, oauth
from app.core.config import settings

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    description="RAG-powered AI application for understanding software repositories.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _backfill_qdrant_payload_indexes() -> None:
    """
    Ensure the repository_id keyword payload index exists on all collections.
    Required for scroll() with filter to work (Milestone 10 workspace fix).
    Idempotent — safe to run every startup.
    """
    try:
        from app.db.session import SessionLocal
        from app.models.repository import Repository, RepositoryStatus
        from app.services.qdrant_service import QdrantService

        db = SessionLocal()
        try:
            names = [
                r.qdrant_collection_name
                for r in db.query(Repository.qdrant_collection_name)
                .filter(Repository.status == RepositoryStatus.READY)
                .all()
            ]
        finally:
            db.close()

        if names:
            QdrantService().ensure_payload_index_for_all(names)
            logger.info("Back-filled Qdrant payload indexes for %d collection(s).", len(names))
    except Exception:                
        logger.warning("Qdrant payload index back-fill failed (non-fatal).", exc_info=True)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler so unexpected errors return a clean JSON response, not a stack trace."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred. Please try again."},
    )


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Simple liveness/readiness probe for Railway."""
    return {"status": "ok", "environment": settings.ENVIRONMENT}


                    
app.include_router(auth.router, prefix="/api/v1")
app.include_router(repositories.router, prefix="/api/v1")
app.include_router(oauth.router, prefix="/api/v1")
