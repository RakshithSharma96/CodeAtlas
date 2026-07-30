"""
Application configuration.

Loads all runtime configuration from environment variables using Pydantic
Settings. This is the single source of truth for config across the app -
no module should read os.environ directly; import `settings` instead.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings, sourced from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

                                                                        
         
                                                                        
    APP_NAME: str = "AI Codebase Assistant"
    ENVIRONMENT: str = Field(default="development")                            
    DEBUG: bool = Field(default=True)

                                                                        
          
                                                                        
    CORS_ORIGINS: str = Field(default="http://localhost:5173")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

                                                                        
                                
                                                                        
    DATABASE_URL: str = Field(
        ...,
        description="Neon PostgreSQL connection string, e.g. "
        "postgresql+psycopg://user:password@host/dbname?sslmode=require",
    )

                                                                        
                        
                                                                        
    JWT_SECRET_KEY: str = Field(..., description="Secret key used to sign JWTs")
    JWT_ALGORITHM: str = Field(default="HS256")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60 * 24)            

                                                                        
                                    
                                                                        
    QDRANT_URL: str = Field(..., description="Qdrant Cloud cluster URL")
    QDRANT_API_KEY: str = Field(..., description="Qdrant Cloud API key")
    QDRANT_COLLECTION_NAME: str = Field(default="codebase_chunks")

                                                                        
                              
                                                                        
    GROQ_API_KEY: str = Field(..., description="Groq API key")
    GROQ_MODEL: str = Field(
        default="qwen/qwen3.6-27b",
        description=(
            "Groq model id used for chat completions. "
            "NOTE: qwen/qwen3-32b is deprecated (shutdown 2026-07-17). "
            "Default is qwen/qwen3.6-27b; openai/gpt-oss-120b is the fallback."
        ),
    )

                                                                        
                               
                                                                        
    CHAT_RETRIEVAL_K: int = Field(
        default=24,
        description=(
            "Number of chunks pulled from Qdrant semantic search BEFORE "
            "reranking (Milestone 4.1; widened in Milestone 6). Kept much "
            "wider than CHAT_TOP_K so the multi-factor intent-aware reranker "
            "(app/services/chunk_reranker.py) has enough candidates to promote "
            "README/entrypoint/auth/db/api files over lockfiles/CI/generated "
            "files that rank high on embedding similarity alone."
        ),
    )
    CHAT_TOP_K: int = Field(
        default=6,
        description=(
            "Number of chunks actually sent to the LLM after reranking. "
            "Higher values give more context but consume more of the LLM's "
            "context window. 4-6 is a good balance for bge-small-en-v1.5 + "
            "a free-tier Groq model."
        ),
    )
    CHAT_MAX_CHUNKS_PER_FILE: int = Field(
        default=2,
        description=(
            "Diversity cap (Milestone 6, Problem 10): the reranker selects at "
            "most this many chunks from any single file for the final LLM "
            "context, so a broad question returns README + app.py + service.py "
            "+ config.py instead of four chunks of the same README. Set to 0 "
            "to disable the cap."
        ),
    )
    CHAT_MAX_TOKENS: int = Field(
        default=1024,
        description=(
            "Maximum tokens the LLM may generate per chat response. "
            "Conservative default for Groq free-tier rate limits."
        ),
    )

                                                                        
                                         
                                                                        
    EMBEDDING_MODEL_NAME: str = Field(default="BAAI/bge-small-en-v1.5")
    EMBEDDING_DIMENSION: int = Field(default=384)
    EMBEDDING_BATCH_SIZE: int = Field(
        default=64,
        description=(
            "Batch size used by both embedding backends during indexing. "
            "Larger batches reduce per-call overhead; 64 is a good CPU default "
            "for both ONNX Runtime (FastEmbed) and PyTorch (sentence-transformers)."
        ),
    )
    EMBEDDING_BACKEND: str = Field(
        default="fastembed",
        description=(
            "Which embedding backend to use. Options: "
            "'fastembed' (ONNX Runtime — default, 2-4× faster on CPU) or "
            "'sentence-transformers' (PyTorch fallback). "
            "Both produce identical 384-dim vectors for BAAI/bge-small-en-v1.5, "
            "so switching does not require re-indexing existing collections."
        ),
    )
    EMBEDDING_ONNX_THREADS: int = Field(
        default=4,
        description=(
            "Number of intra-op threads for ONNX Runtime (FastEmbed backend). "
            "Limits CPU thread explosion on high core-count machines. "
            "4 is a good default; set to 1 for minimal RAM usage."
        ),
    )

                                                                        
                                      
                                                                        
    INDEXING_INCLUDE_TESTS: bool = Field(
        default=False,
        description=(
            "Global default: whether test files/dirs are indexed. "
            "Can be overridden per-request via include_tests in the API payload."
        ),
    )
    INDEXING_INCLUDE_DOCS: bool = Field(
        default=False,
        description=(
            "Global default: whether files inside docs/ dirs are indexed. "
            "Top-level docs (README.md, ARCHITECTURE.md) are always included. "
            "Can be overridden per-request via include_docs in the API payload."
        ),
    )

                                                                        
                              
                                                                        
    MAX_UPLOAD_SIZE_MB: int = Field(default=50)
    ALLOWED_UPLOAD_EXTENSIONS: str = Field(default=".zip")
    UPLOAD_STORAGE_DIR: str = Field(
        default="tmp_uploads",
        description=(
            "Directory (relative to the backend process's working directory, or "
            "absolute) where uploaded ZIPs are staged before/during indexing. "
            "Git-ignored; contents are temporary."
        ),
    )

                                                                        
                  
                                                                        
    GITHUB_CLIENT_ID: str | None = Field(default=None, description="GitHub OAuth App Client ID")
    GITHUB_CLIENT_SECRET: str | None = Field(default=None, description="GitHub OAuth App Client Secret")


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor so env parsing only happens once per process."""
    return Settings()


settings = get_settings()
