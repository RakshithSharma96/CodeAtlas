"""
ChatService — stateless RAG question-answering pipeline for a single repository.

Per ARCHITECTURE.md §4, no chat history, conversation state, or LLM responses
are persisted to the database. Every call is fully independent.

Pipeline
--------
User question
    → SemanticSearchService.search()    embed question + Qdrant nearest-neighbour
    → ChunkReranker.rerank()            heuristic rerank (Milestone 4.1)
    → PromptBuilder.build_messages()    assemble grounded system+user prompt
    → LLMService.chat_complete()        Groq inference
    → ChatResponse                      structured answer + cited sources
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Iterator

from app.core.config import settings
from app.models.repository import Repository, RepositoryStatus
from app.schemas.chat import ChatResponse, SourceChunk
from app.services.chunk_reranker import ChunkReranker
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService, LLMServiceError
from app.services.qdrant_service import QdrantService, SearchResult
from app.services.query_intent import IntentClassifier

logger = logging.getLogger(__name__)

                                                                              
                                                                           
                                
_PREVIEW_CHARS = 300

                                                                         
 
                                                                         
                                                                             
                                                                             
                         
                                                                                
                                                                                
                                                                  
                                                                            
_SYSTEM_PROMPT = """\
You are CodeAtlas, an expert AI software engineer helping a developer understand a \
specific repository. You are given code snippets retrieved from that repository, each \
labelled with its file path and line range.

How to use your two sources of knowledge:

1. REPOSITORY-SPECIFIC facts — what THIS project does, how ITS code is structured, \
which files/functions exist, how a feature is implemented here — MUST come only from \
the provided snippets. Never invent files, functions, classes, or behaviour that are \
not shown. When you state a fact about this repository, cite the file and lines you \
got it from (e.g. `src/auth.py:L12-L45`).

2. GENERAL knowledge — programming concepts, language/framework behaviour, industry \
best practices, algorithm explanations, how a library normally works — you MAY answer \
from your own expertise even if it is not in the snippets. Make it clear when you are \
speaking generally versus describing this repository (e.g. "In general, JWT auth \
works like… — and in this repo, that is implemented in `auth.py`.").

Rules:
- If the snippets are insufficient to answer a REPOSITORY-SPECIFIC question, say so \
plainly (e.g. "I can't find that in the indexed code — it may live in a file that \
wasn't indexed.") and, if useful, add relevant general guidance clearly labelled as \
general. Do NOT fabricate repository details to fill the gap.
- Never present general knowledge as if it were verified fact about this repository.
- Be concise and precise. Prefer concrete file/line references over long prose.
- Do not include any internal reasoning, planning, or <think> content in your answer — \
reply with the final answer only.
"""


class ChatServiceError(Exception):
    """Raised for chat-pipeline failures with a user-safe message and HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class SemanticSearchService:
    """
    Embeds a user question and retrieves the top-K most relevant code chunks
    from the repository's Qdrant collection.
    """

    def __init__(self) -> None:
        self._embedding_service = EmbeddingService()
        self._qdrant_service = QdrantService()

    def search(
        self,
        query_text: str,
        collection_name: str,
        top_k: int,
    ) -> list[SearchResult]:
        """
        Return the ``top_k`` code chunks most similar to ``query_text``.

        Parameters
        ----------
        query_text:
            The text embedded for retrieval. This is the *internal, rewritten*
            query (original question + intent-specific expansion vocabulary),
            not necessarily what the user typed — see
            ``IntentClassifier.build_search_query`` (Milestone 6, Problem 5).
        collection_name:
            Qdrant collection for the repository (``repository.qdrant_collection_name``).
        top_k:
            Maximum number of chunks to retrieve. Controlled by
            ``settings.CHAT_RETRIEVAL_K``.
        """
        query_vector = self._embedding_service.embed_text(query_text)
        return self._qdrant_service.search_chunks(
            collection_name=collection_name,
            query_vector=query_vector,
            top_k=top_k,
        )


class PromptBuilder:
    """
    Assembles the Groq message list from the user's question and retrieved chunks.

    Pure / stateless: no external calls, no side effects. Kept as a class
    (rather than a module-level function) so it can be independently tested
    and swapped without touching ``ChatService``.
    """

    def build_messages(
        self,
        question: str,
        chunks: list[SearchResult],
        *,
        system_prompt: str = _SYSTEM_PROMPT,
        grounded: bool = True,
    ) -> list[dict[str, str]]:
        """
        Return a list of OpenAI-compatible chat messages.

        The system message carries the behavioural rules (hallucination guard).
        The user message contains the formatted context blocks followed by the
        developer's question.

        Parameters
        ----------
        system_prompt:
            The system-role instruction. Defaults to the repository-grounded
            prompt so existing callers (``ChatService``) are unchanged; the
            multi-agent layer (Milestone 9A) passes each agent's own prompt.
        grounded:
            Whether this call is retrieval-grounded. When ``True`` (repository /
            hybrid agents) and no chunks were retrieved, the user message
            explicitly notes that so the model follows its "don't fabricate"
            rule. When ``False`` (knowledge / code-generation agents that don't
            retrieve), the user message is simply the question.
        """
        context_blocks: list[str] = []
        for i, chunk in enumerate(chunks, start=1):
            lang_label = f" ({chunk.language})" if chunk.language else ""
            header = (
                f"[Snippet {i}] {chunk.file_path}"
                f":L{chunk.start_line}-{chunk.end_line}"
                f"{lang_label} — {chunk.chunk_type}"
            )
            context_blocks.append(f"{header}\n```\n{chunk.text}\n```")

        if context_blocks:
            context_section = "\n\n".join(context_blocks)
            user_content = (
                f"Here are the most relevant code snippets from the repository:\n\n"
                f"{context_section}\n\n"
                f"---\n\n"
                f"Question: {question}"
            )
        elif grounded:
                                                                              
            user_content = (
                f"No relevant code snippets were found in the repository index.\n\n"
                f"Question: {question}"
            )
        else:
                                                                             
                                                                     
            user_content = f"Question: {question}"

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]


def _make_preview(text: str, max_chars: int = _PREVIEW_CHARS) -> str:
    """
    Return the first ``max_chars`` characters of ``text``, trimmed to the
    nearest whitespace boundary so the preview doesn't end mid-word.
    Appends an ellipsis when the text was actually truncated.
    """
    text = text.strip()
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars]
                                                                 
    last_space = truncated.rfind(" ")
    if last_space > max_chars // 2:
        truncated = truncated[:last_space]
    return truncated.rstrip() + " …"


class ChatService:
    """
    Top-level orchestrator for the RAG chat pipeline.

    Instantiate once per request; all sub-services are lightweight to construct.
    """

    def __init__(self) -> None:
        self._search_service = SemanticSearchService()
        self._intent_classifier = IntentClassifier()
        self._reranker = ChunkReranker()
        self._prompt_builder = PromptBuilder()
        self._llm_service = LLMService()

    def answer(self, question: str, repository: Repository) -> ChatResponse:
        """
        Answer ``question`` using code chunks retrieved from ``repository``.

        Parameters
        ----------
        question:
            The developer's natural-language question.
        repository:
            The ``Repository`` ORM row. Must have ``status == READY`` and a
            valid ``qdrant_collection_name``.

        Raises
        ------
        ChatServiceError
            400 if the repository is not yet READY.
            503 (re-wrapped from LLMServiceError) if the Groq API is unavailable.
        """
        if repository.status != RepositoryStatus.READY:
            raise ChatServiceError(
                f"Repository '{repository.name}' is not ready for queries "
                f"(current status: {repository.status.value}). "
                "Wait until indexing completes before sending chat requests.",
                status_code=400,
            )

                                                                           
                                                                                
                                                                    
        intent = self._intent_classifier.classify(question)
        search_query = self._intent_classifier.build_search_query(question, intent)
        terms = self._intent_classifier.salient_terms(question)
        logger.info(
            "Question intent=%s, salient_terms=%s (repository %s)",
            intent.value,
            terms,
            repository.id,
        )

                                                                                 
        retrieval_k = settings.CHAT_RETRIEVAL_K
        final_k = settings.CHAT_TOP_K
        candidate_chunks = self._search_service.search(
            query_text=search_query,
            collection_name=repository.qdrant_collection_name,
            top_k=retrieval_k,
        )
        logger.info(
            "Retrieved %d/%d candidate chunks for repository %s",
            len(candidate_chunks),
            retrieval_k,
            repository.id,
        )

                                                                            
                                                                  
        chunks = self._reranker.rerank(
            candidate_chunks,
            top_n=final_k,
            intent=intent,
            terms=terms,
            max_per_file=settings.CHAT_MAX_CHUNKS_PER_FILE,
        )
        logger.info(
            "Reranked to %d/%d chunks for repository %s: %s",
            len(chunks),
            final_k,
            repository.id,
            [c.file_path for c in chunks],
        )

                                       
        messages = self._prompt_builder.build_messages(question=question, chunks=chunks)

                          
        try:
            answer_text = self._llm_service.chat_complete(messages)
        except LLMServiceError as exc:
            raise ChatServiceError(exc.message, status_code=exc.status_code) from exc

                                                                   
        source_chunks = [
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

        return ChatResponse(
            answer=answer_text,
            sources=source_chunks,
            model=settings.GROQ_MODEL,
            repository_id=uuid.UUID(str(repository.id)),
        )

    def _retrieve_and_build(
        self, question: str, repository: Repository
    ) -> tuple[list[dict[str, str]], list[SourceChunk]]:
        """
        Shared retrieval path (Milestone 8): intent → search → rerank → prompt.

        Returns the LLM ``messages`` plus the ``SourceChunk`` list to surface to
        the client. Identical logic to steps 0-3/5 of :meth:`answer`; extracted so
        the streaming path reuses the exact same retrieval/rerank/prompt without
        changing any of that behaviour.
        """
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
            "[stream] intent=%s reranked to %d chunks for repository %s: %s",
            intent.value,
            len(chunks),
            repository.id,
            [c.file_path for c in chunks],
        )

        messages = self._prompt_builder.build_messages(question=question, chunks=chunks)
        source_chunks = [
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
        return messages, source_chunks

    def answer_stream(
        self, question: str, repository: Repository
    ) -> tuple[list[SourceChunk], Iterator[str]]:
        """
        Streaming counterpart to :meth:`answer` (Milestone 8).

        Runs the *same* retrieval + rerank + prompt pipeline, then returns:
          * the resolved ``sources`` (available immediately, so the UI can show
            citations while the answer is still streaming), and
          * a generator yielding answer text deltas from the LLM.

        Raises
        ------
        ChatServiceError
            400 if the repository is not yet READY. LLM/network failures surface
            as ``LLMServiceError`` while the generator is consumed.
        """
        if repository.status != RepositoryStatus.READY:
            raise ChatServiceError(
                f"Repository '{repository.name}' is not ready for queries "
                f"(current status: {repository.status.value}). "
                "Wait until indexing completes before sending chat requests.",
                status_code=400,
            )

        messages, source_chunks = self._retrieve_and_build(question, repository)
        token_stream = self._llm_service.chat_complete_stream(messages)
        return source_chunks, token_stream
