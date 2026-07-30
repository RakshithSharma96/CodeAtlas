"""
Agent architecture — shared base for CodeAtlas's multi-agent chat (Milestone 9A).

The chat surface exposes ONE endpoint. A caller selects an *agent* (repository,
knowledge, hybrid, tutor, generate) and the :class:`AgentRouter` dispatches to
the matching :class:`Agent` implementation. Every agent shares the same
retrieval / rerank / embedding / LLM machinery — only the *behaviour* differs:

  * whether retrieval runs at all (and whether it may run conditionally),
  * the system prompt injected into the LLM call,
  * the failure contract (grounded refusal vs. always-answer).

This module holds the pieces every agent reuses:

  * :class:`Agent`          — the abstract interface (``answer`` / ``answer_stream``).
  * :class:`RetrievalEngine`— thin wrapper over the *unchanged* intent →
    semantic-search → rerank pipeline (shared, not duplicated per agent).
  * :class:`BaseAgent`      — a template-method base that composes retrieval +
    prompt-building + LLM into the two public methods, with hooks each concrete
    agent overrides.

DO NOT MODIFY guarantees: embedding, Qdrant retrieval, reranking, intent
classification, and indexing are used exactly as ``ChatService`` uses them —
this layer only *composes* them differently. The shared building blocks
(``SemanticSearchService``, ``PromptBuilder``, ``_make_preview``,
``ChatServiceError``) are imported from ``chat_service`` rather than reimplemented.
"""

from __future__ import annotations

import abc
import logging
import uuid
from collections.abc import Iterator

from app.core.config import settings
from app.models.repository import Repository, RepositoryStatus
from app.schemas.chat import ChatResponse, SourceChunk
from app.services.chat_service import (
    ChatServiceError,
    PromptBuilder,
    SemanticSearchService,
    _make_preview,
)
from app.services.chunk_reranker import ChunkReranker
from app.services.llm_service import LLMService, LLMServiceError
from app.services.qdrant_service import SearchResult
from app.services.query_intent import IntentClassifier

logger = logging.getLogger(__name__)


class RetrievalEngine:
    """
    Shared repository-retrieval pipeline reused by every grounded agent.

    Wraps the *exact* same steps ``ChatService`` runs — intent classification,
    internal query rewrite, semantic search, multi-factor rerank — so agents get
    identical retrieval behaviour without copying the logic. Nothing here changes
    embedding, Qdrant, or reranking; it only calls them.
    """

    def __init__(self) -> None:
        self._search_service = SemanticSearchService()
        self._intent_classifier = IntentClassifier()
        self._reranker = ChunkReranker()

    def retrieve(self, question: str, repository: Repository) -> list[SearchResult]:
        """Return the final reranked chunk set for ``question`` against ``repository``."""
        intent = self._intent_classifier.classify(question)
        search_query = self._intent_classifier.build_search_query(question, intent)
        terms = self._intent_classifier.salient_terms(question)

        candidate_chunks = self._search_service.search(
            query_text=search_query,
            collection_name=repository.qdrant_collection_name,
            top_k=settings.CHAT_RETRIEVAL_K,
        )
        chunks = self._reranker.rerank(
            candidate_chunks,
            top_n=settings.CHAT_TOP_K,
            intent=intent,
            terms=terms,
            max_per_file=settings.CHAT_MAX_CHUNKS_PER_FILE,
        )
        logger.info(
            "[agent] intent=%s retrieved %d→%d chunks for repository %s: %s",
            intent.value,
            len(candidate_chunks),
            len(chunks),
            repository.id,
            [c.file_path for c in chunks],
        )
        return chunks


def _to_source_chunks(chunks: list[SearchResult]) -> list[SourceChunk]:
    """Project reranked search results into the API ``SourceChunk`` shape."""
    return [
        SourceChunk(
            file_path=chunk.file_path,
            language=chunk.language,
            chunk_type=chunk.chunk_type,
            start_line=chunk.start_line,
            end_line=chunk.end_line,
            score=round(chunk.score, 4),
            text_preview=_make_preview(chunk.text),
        )
        for chunk in chunks
    ]


class Agent(abc.ABC):
    """
    Abstract chat agent. Every agent answers through ONE unified contract so the
    router can treat them interchangeably.
    """

                                                                              
    name: str = ""
                                                                 
    description: str = ""

    @abc.abstractmethod
    def answer(self, question: str, repository: Repository) -> ChatResponse:
        """Answer ``question`` and return a complete :class:`ChatResponse`."""

    @abc.abstractmethod
    def answer_stream(
        self, question: str, repository: Repository
    ) -> tuple[list[SourceChunk], Iterator[str]]:
        """
        Streaming counterpart. Returns the resolved sources (available
        immediately) plus a generator yielding answer-text deltas.
        """


class BaseAgent(Agent):
    """
    Template-method base implementing the shared answer/stream flow.

    Concrete agents customise behaviour by setting class attributes and, where
    needed, overriding the small hooks:

      * ``system_prompt``      — the agent's own system-role instruction.
      * ``uses_retrieval``     — default retrieval policy for the agent.
      * ``require_grounding``  — if True, an empty retrieval short-circuits to
        ``insufficient_context_message`` instead of calling the LLM (Repository
        agent's grounded-refusal contract).
      * ``_should_retrieve()`` — per-question retrieval decision (Generate agent
        overrides to retrieve only on explicit "this repository" requests).
    """

    name: str = ""
    system_prompt: str = ""
    description: str = ""

                                                      
    uses_retrieval: bool = False
                                                         
    require_grounding: bool = False
                                                                           
    insufficient_context_message: str = ""

    def __init__(self) -> None:
        self._llm_service = LLMService()
        self._prompt_builder = PromptBuilder()
                                                                               
        self._retrieval = RetrievalEngine()

                                                                            

    def _should_retrieve(self, question: str) -> bool:                       
        """Whether to run repository retrieval for this specific question."""
        return self.uses_retrieval

    def _build_messages(
        self, question: str, chunks: list[SearchResult], *, retrieved: bool
    ) -> list[dict[str, str]]:
        """Assemble the LLM messages using this agent's system prompt."""
        return self._prompt_builder.build_messages(
            question=question,
            chunks=chunks,
            system_prompt=self.system_prompt,
            grounded=retrieved,
        )

                                                                            

    def _prepare(
        self, question: str, repository: Repository
    ) -> tuple[list[dict[str, str]] | None, list[SourceChunk], str | None]:
        """
        Run the shared pre-LLM flow.

        Returns ``(messages, sources, canned_answer)``. When ``canned_answer`` is
        not ``None``, the caller must return it directly WITHOUT calling the LLM
        (the Repository agent's grounded refusal).
        """
        retrieved = self._should_retrieve(question)

                                                                             
                                                                          
                                                                           
        if retrieved and repository.status != RepositoryStatus.READY:
            raise ChatServiceError(
                f"Repository '{repository.name}' is not ready for queries "
                f"(current status: {repository.status.value}). "
                "Wait until indexing completes before sending chat requests.",
                status_code=400,
            )

        chunks: list[SearchResult] = []
        if retrieved:
            chunks = self._retrieval.retrieve(question, repository)

        if self.require_grounding and not chunks:
            logger.info(
                "[agent=%s] grounded refusal: no retrieval context for repository %s",
                self.name,
                repository.id,
            )
            return None, [], self.insufficient_context_message

        messages = self._build_messages(question, chunks, retrieved=retrieved)
        sources = _to_source_chunks(chunks)
        return messages, sources, None

    def _response(
        self, answer: str, sources: list[SourceChunk], repository: Repository
    ) -> ChatResponse:
        return ChatResponse(
            answer=answer,
            sources=sources,
            model=settings.GROQ_MODEL,
            repository_id=uuid.UUID(str(repository.id)),
            agent=self.name,
        )

    def answer(self, question: str, repository: Repository) -> ChatResponse:
        messages, sources, canned = self._prepare(question, repository)
        if canned is not None:
            return self._response(canned, [], repository)
        try:
            answer_text = self._llm_service.chat_complete(messages)
        except LLMServiceError as exc:
            raise ChatServiceError(exc.message, status_code=exc.status_code) from exc
        return self._response(answer_text, sources, repository)

    def answer_stream(
        self, question: str, repository: Repository
    ) -> tuple[list[SourceChunk], Iterator[str]]:
        messages, sources, canned = self._prepare(question, repository)
        if canned is not None:
            def _canned_stream() -> Iterator[str]:
                yield canned

            return [], _canned_stream()
        token_stream = self._llm_service.chat_complete_stream(messages)
        return sources, token_stream
