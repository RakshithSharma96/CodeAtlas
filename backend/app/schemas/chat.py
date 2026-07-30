"""Pydantic schemas for the stateless RAG chat endpoint."""

import uuid
from enum import Enum

from pydantic import BaseModel, Field


class AgentType(str, Enum):
    """
    Selectable chat agents (Milestone 9A). All share ONE chat endpoint; the
    ``AgentRouter`` dispatches to the matching pipeline.

    - ``repository`` — grounded repository understanding (default).
    - ``knowledge``  — general programming assistant, no retrieval.
    - ``hybrid``     — repository context + general/industry knowledge.
    - ``tutor``      — educational, teaches line-by-line.
    - ``generate``   — code generation (grounded only on explicit request).
    """

    REPOSITORY = "repository"
    KNOWLEDGE = "knowledge"
    HYBRID = "hybrid"
    TUTOR = "tutor"
    GENERATE = "generate"


class ChatRequest(BaseModel):
    """Payload for POST /repositories/{repository_id}/chat."""

    question: str = Field(
        min_length=1,
        max_length=50000,
        description="Natural-language question about the repository's code.",
    )
    agent: AgentType = Field(
        default=AgentType.REPOSITORY,
        description=(
            "Which AI agent handles the request. Omitted → 'repository' "
            "(backwards compatible with pre-9A clients)."
        ),
    )


class SourceChunk(BaseModel):
    """
    A retrieved code chunk used as context for the answer.

    ``text_preview`` is the first ~300 characters of the chunk text so the
    frontend can display exactly which code informed the answer without
    embedding the full chunk in the response.
    """

    file_path: str
    language: str | None
    chunk_type: str
    start_line: int
    end_line: int
    score: float = Field(description="Cosine similarity score (0-1, higher = more relevant).")
    text_preview: str = Field(
        description="First ~300 characters of the matched chunk, for frontend display."
    )


class ChatResponse(BaseModel):
    """Response for POST /repositories/{repository_id}/chat."""

    answer: str = Field(description="The LLM's answer, grounded in the retrieved code context.")
    sources: list[SourceChunk] = Field(
        description="Code chunks retrieved from Qdrant and used as context."
    )
    model: str = Field(description="The Groq model that generated the answer.")
    repository_id: uuid.UUID
    agent: AgentType = Field(
        default=AgentType.REPOSITORY,
        description="The agent that produced this answer (Milestone 9A).",
    )
