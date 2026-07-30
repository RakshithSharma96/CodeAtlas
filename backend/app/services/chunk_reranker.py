"""
ChunkReranker — multi-factor, intent-aware reranker applied after Qdrant
semantic search and before the final chunks are sent to the LLM.

Semantic similarity alone behaves like "search", not "repository
understanding": for "what does this repository do?" it happily surfaces
``publish.yaml``, ``contributing.rst`` and workflow files because their
embeddings sit near the question, while the README and entry points rank
lower. This reranker fixes that by scoring each candidate on *several* signals
(Problem 1, Problem 3):

    adjusted = semantic_score
             + intent↔category affinity      (README for overview, auth.py for auth, …)
             + salient-term / filename match  (implementation questions)
             + universal structural boosts    (README / entrypoints / docs)
             − universal noise penalties       (lockfiles / CI / generated / tests)

It then applies **diversity** (Problem 10): a per-file cap so the final context
isn't four chunks of the same README, but a spread across README + app.py +
service.py + config.py.

Everything is derived from the chunk's ``file_path`` + payload, so it works on
collections indexed before categories existed (categories are recomputed from
the path via :func:`file_classifier.classify_path`). Still a single
``rerank()`` entry point so a learned cross-encoder can replace it later.
"""

from __future__ import annotations

import logging

from app.services.file_classifier import FileCategory, classify_path
from app.services.qdrant_service import SearchResult
from app.services.query_intent import QueryIntent

logger = logging.getLogger(__name__)


                                                                        
                                                                             
                                                                         
                                                                    
                                                                        
C = FileCategory
I = QueryIntent

_AFFINITY: dict[QueryIntent, dict[FileCategory, float]] = {
    I.REPOSITORY_OVERVIEW: {
        C.README: 0.45,
        C.PROJECT_DESCRIPTOR: 0.30,
        C.DOCS: 0.22,
        C.ENTRYPOINT: 0.30,
        C.SERVICE: 0.10,
        C.API: 0.08,
        C.TEST: -0.30,
        C.CI: -0.35,
        C.LOCKFILE: -0.45,
        C.GENERATED: -0.35,
        C.CONFIG: -0.10,
    },
    I.ARCHITECTURE: {
        C.README: 0.28,
        C.DOCS: 0.30,
        C.ENTRYPOINT: 0.25,
        C.SERVICE: 0.22,
        C.MODEL: 0.15,
        C.API: 0.15,
        C.PROJECT_DESCRIPTOR: 0.12,
        C.TEST: -0.25,
        C.CI: -0.25,
        C.LOCKFILE: -0.40,
        C.GENERATED: -0.30,
    },
    I.IMPLEMENTATION: {
        C.SOURCE: 0.10,
        C.SERVICE: 0.12,
        C.API: 0.10,
        C.MODEL: 0.08,
        C.README: -0.05,
        C.LOCKFILE: -0.40,
        C.CI: -0.25,
        C.GENERATED: -0.30,
        C.TEST: -0.15,
    },
    I.CONFIGURATION: {
        C.CONFIG: 0.40,
        C.PROJECT_DESCRIPTOR: 0.25,
        C.README: 0.08,
        C.LOCKFILE: -0.20,
        C.GENERATED: -0.25,
        C.TEST: -0.15,
    },
    I.API: {
        C.API: 0.42,
        C.SERVICE: 0.15,
        C.ENTRYPOINT: 0.12,
        C.MODEL: 0.08,
        C.LOCKFILE: -0.40,
        C.CI: -0.25,
        C.GENERATED: -0.30,
        C.TEST: -0.10,
    },
    I.AUTHENTICATION: {
        C.AUTH: 0.48,
        C.API: 0.15,
        C.SERVICE: 0.12,
        C.MODEL: 0.10,
        C.CONFIG: 0.08,
        C.LOCKFILE: -0.40,
        C.CI: -0.25,
        C.GENERATED: -0.30,
        C.TEST: -0.10,
    },
    I.DATABASE: {
        C.DATABASE: 0.45,
        C.MODEL: 0.30,
        C.SERVICE: 0.12,
        C.CONFIG: 0.08,
        C.LOCKFILE: -0.40,
        C.CI: -0.25,
        C.GENERATED: -0.30,
        C.TEST: -0.10,
    },
    I.TESTING: {
                                                                
        C.TEST: 0.45,
        C.CI: 0.10,
        C.SERVICE: 0.05,
        C.LOCKFILE: -0.30,
        C.GENERATED: -0.20,
    },
    I.DEPLOYMENT: {
        C.CI: 0.42,
        C.CONFIG: 0.25,
        C.PROJECT_DESCRIPTOR: 0.18,
        C.DOCS: 0.12,
        C.README: 0.10,
        C.LOCKFILE: -0.15,
        C.GENERATED: -0.20,
        C.TEST: -0.10,
    },
    I.CODE_GENERATION: {
        C.SOURCE: 0.12,
        C.SERVICE: 0.10,
        C.API: 0.08,
        C.MODEL: 0.08,
        C.LOCKFILE: -0.40,
        C.CI: -0.25,
        C.GENERATED: -0.35,
    },
    I.GENERAL_PROGRAMMING: {
        C.LOCKFILE: -0.30,
        C.CI: -0.20,
        C.GENERATED: -0.25,
    },
}

                                                                            
                                                                        
_UNIVERSAL_PENALTIES: dict[FileCategory, float] = {
    C.LOCKFILE: -0.35,
    C.GENERATED: -0.25,
    C.CI: -0.20,
}

                                                                      
_TERM_BASENAME_BOOST = 0.18
_TERM_PATH_BOOST = 0.08
_TERM_BOOST_CAP = 0.30                                                 


class ChunkReranker:
    """Reorders + diversifies semantic-search hits using multi-factor heuristics."""

    def rerank(
        self,
        chunks: list[SearchResult],
        top_n: int,
        *,
        intent: QueryIntent | None = None,
        terms: list[str] | None = None,
        max_per_file: int | None = None,
    ) -> list[SearchResult]:
        """
        Return the best ``top_n`` chunks, reordered by adjusted score and
        diversified across files.

        Parameters
        ----------
        chunks:
            Candidate hits from Qdrant (already ordered by cosine score).
        top_n:
            How many chunks to keep for the LLM prompt.
        intent:
            Detected :class:`QueryIntent`; steers category affinity. When None
            the reranker still applies universal boosts/penalties.
        terms:
            Salient query tokens for filename/symbol matching.
        max_per_file:
            Diversity cap — at most this many chunks from any single file are
            selected before the remaining slots pull the next-best *other*
            files. None disables the cap.

        The original semantic ``score`` on each returned ``SearchResult`` is
        left untouched (it's still shown to the user); only ordering/selection
        uses the adjusted score.
        """
        if not chunks:
            return chunks

        terms = terms or []
        scored = [
            (self._adjusted_score(chunk, intent, terms), chunk) for chunk in chunks
        ]
        scored.sort(key=lambda pair: pair[0], reverse=True)

        selected = self._select_diverse(scored, top_n, max_per_file)

        logger.debug(
            "Reranked %d chunks (intent=%s) -> kept %d: %s",
            len(chunks),
            intent.value if intent else "none",
            len(selected),
            [c.file_path for c in selected],
        )
        return selected

                                                                        

    def _adjusted_score(
        self,
        chunk: SearchResult,
        intent: QueryIntent | None,
        terms: list[str],
    ) -> float:
        category = self._category_of(chunk)
        adjustment = 0.0

                                                                            
        affinity_map = _AFFINITY.get(intent) if intent is not None else None
        if affinity_map is not None and category in affinity_map:
            adjustment += affinity_map[category]
        elif category in _UNIVERSAL_PENALTIES:
            adjustment += _UNIVERSAL_PENALTIES[category]

                                                                               
        adjustment += self._term_match_boost(chunk.file_path, terms)

        return chunk.score + adjustment

    @staticmethod
    def _category_of(chunk: SearchResult) -> FileCategory:
                                                                              
                                                                           
        raw = getattr(chunk, "category", None)
        if raw:
            try:
                return FileCategory(raw)
            except ValueError:
                pass
        return classify_path(chunk.file_path)

    @staticmethod
    def _term_match_boost(file_path: str, terms: list[str]) -> float:
        if not terms:
            return 0.0
        path = file_path.replace("\\", "/").lower()
        basename = path.rsplit("/", 1)[-1]
        boost = 0.0
        for term in terms:
            if term in basename:
                boost += _TERM_BASENAME_BOOST
            elif term in path:
                boost += _TERM_PATH_BOOST
        return min(boost, _TERM_BOOST_CAP)

    @staticmethod
    def _select_diverse(
        scored: list[tuple[float, SearchResult]],
        top_n: int,
        max_per_file: int | None,
    ) -> list[SearchResult]:
        """
        Greedily take the highest-scoring chunks while capping how many come
        from any one file, so the final context spans multiple files. If the
        cap leaves fewer than ``top_n`` chunks (small repos, few files), the
        remaining slots are back-filled from the leftovers in score order.
        """
        if max_per_file is None or max_per_file <= 0:
            return [chunk for _, chunk in scored[:top_n]]

        per_file: dict[str, int] = {}
        selected: list[SearchResult] = []
        leftovers: list[SearchResult] = []

        for _, chunk in scored:
            if len(selected) >= top_n:
                break
            count = per_file.get(chunk.file_path, 0)
            if count < max_per_file:
                selected.append(chunk)
                per_file[chunk.file_path] = count + 1
            else:
                leftovers.append(chunk)

                                                        
        if len(selected) < top_n:
            for chunk in leftovers:
                if len(selected) >= top_n:
                    break
                selected.append(chunk)

        return selected
