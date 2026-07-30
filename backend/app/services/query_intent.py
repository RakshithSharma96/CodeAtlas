"""
QueryIntent + IntentClassifier — detect *what kind* of question the user is
asking BEFORE retrieval, and rewrite the query internally for better embedding
recall.

Two responsibilities (Problem 4 + Problem 5):

  1. **Intent detection** — classify a raw question into one of a fixed set of
     intents (repository overview, architecture, implementation, config, API,
     auth, database, testing, deployment, code generation, general
     programming). The detected intent then steers the reranker toward the
     files that actually answer that kind of question.

  2. **Query rewriting** — the raw user question is often a poor embedding
     query ("what does this repo do?" embeds far from a README than the phrase
     "repository overview project purpose readme architecture" does). We expand
     the query internally with intent-specific vocabulary *for the embedding
     step only*. The user never sees this — the displayed question is
     unchanged.

Deterministic keyword heuristics, no LLM. This keeps chat latency low and
avoids an extra provider round-trip per question.
"""

from __future__ import annotations

import re
from enum import Enum


class QueryIntent(str, Enum):
    """The kind of question being asked, used to steer reranking."""

    REPOSITORY_OVERVIEW = "repository_overview"
    ARCHITECTURE = "architecture"
    IMPLEMENTATION = "implementation"
    CONFIGURATION = "configuration"
    API = "api"
    AUTHENTICATION = "authentication"
    DATABASE = "database"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    CODE_GENERATION = "code_generation"
    GENERAL_PROGRAMMING = "general_programming"


                                                                        
                                                                              
                                                                         
                                                 
                                                                        

_INTENT_KEYWORDS: dict[QueryIntent, tuple[str, ...]] = {
    QueryIntent.REPOSITORY_OVERVIEW: (
        "what does this repo",
        "what does this repository",
        "what does this project",
        "what is this repo",
        "what is this project",
        "what is this codebase",
        "overview",
        "purpose",
        "high level",
        "high-level",
        "summary",
        "summarize",
        "what does it do",
        "readme",
        "getting started",
        "introduce",
        "tell me about this",
        "explain this project",
        "explain the repo",
    ),
    QueryIntent.ARCHITECTURE: (
        "architecture",
        "design",
        "structure",
        "how is it organized",
        "how is this organized",
        "components",
        "modules",
        "how does the system",
        "data flow",
        "how does it work overall",
        "layers",
        "how do the pieces fit",
    ),
    QueryIntent.AUTHENTICATION: (
        "auth",
        "authentication",
        "authorization",
        "login",
        "logout",
        "jwt",
        "token",
        "session",
        "password",
        "oauth",
        "sign in",
        "sign-in",
        "credential",
        "permission",
        "who can access",
        "security",
    ),
    QueryIntent.DATABASE: (
        "database",
        "db ",
        "schema",
        "models",
        "orm",
        "sql",
        "table",
        "migration",
        "persistence",
        "store data",
        "data model",
        "entities",
        "queries",
        "repository pattern",
    ),
    QueryIntent.API: (
        "api",
        "endpoint",
        "route",
        "routes",
        "controller",
        "rest",
        "graphql",
        "request",
        "response",
        "http",
        "url",
        "handler",
        "which routes",
    ),
    QueryIntent.CONFIGURATION: (
        "config",
        "configuration",
        "setting",
        "settings",
        "environment variable",
        "env var",
        "environment",
        ".env",
        "how do i configure",
        "how to configure",
        "options",
        "feature flag",
    ),
    QueryIntent.TESTING: (
        "test",
        "tests",
        "testing",
        "unit test",
        "integration test",
        "coverage",
        "how is it tested",
        "pytest",
        "jest",
        "spec",
        "fixture",
        "mock",
    ),
    QueryIntent.DEPLOYMENT: (
        "deploy",
        "deployment",
        "ci/cd",
        "cicd",
        "pipeline",
        "docker",
        "kubernetes",
        "release",
        "build process",
        "how is it hosted",
        "infrastructure",
        "github actions",
        "workflow",
    ),
    QueryIntent.CODE_GENERATION: (
        "write a",
        "write code",
        "generate",
        "implement a",
        "create a function",
        "add a function",
        "add a method",
        "give me code",
        "example code",
        "how would i write",
        "scaffold",
        "boilerplate",
        "snippet",
    ),
    QueryIntent.IMPLEMENTATION: (
        "how does",
        "how is",
        "where is",
        "where are",
        "implementation",
        "implemented",
        "function",
        "class",
        "method",
        "logic",
        "handle",
        "where can i find",
        "which file",
        "what does the",
        "responsible for",
    ),
    QueryIntent.GENERAL_PROGRAMMING: (
        "what is the difference between",
        "best practice",
        "best practices",
        "in general",
        "what is a ",
        "explain the concept",
        "how do you usually",
        "pros and cons",
        "when should i use",
    ),
}

                                                                              
                                                                     
_INTENT_EXPANSIONS: dict[QueryIntent, str] = {
    QueryIntent.REPOSITORY_OVERVIEW: (
        "repository overview project purpose readme introduction "
        "main entry point what this project does high level summary"
    ),
    QueryIntent.ARCHITECTURE: (
        "software architecture system design module structure components "
        "how the codebase is organized main packages services"
    ),
    QueryIntent.IMPLEMENTATION: (
        "implementation source code function class method logic"
    ),
    QueryIntent.CONFIGURATION: (
        "configuration settings environment variables config file options"
    ),
    QueryIntent.API: (
        "api endpoints routes controllers request handlers http methods"
    ),
    QueryIntent.AUTHENTICATION: (
        "authentication authorization login jwt token session security password"
    ),
    QueryIntent.DATABASE: (
        "database models schema orm tables persistence data access queries"
    ),
    QueryIntent.TESTING: (
        "tests testing unit tests test cases fixtures assertions"
    ),
    QueryIntent.DEPLOYMENT: (
        "deployment ci cd pipeline build release hosting infrastructure"
    ),
    QueryIntent.CODE_GENERATION: (
        "source code function implementation example usage"
    ),
    QueryIntent.GENERAL_PROGRAMMING: "",
}

_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")

                                                                         
                                                        
_STOPWORDS = frozenset(
    {
        "the", "this", "that", "what", "which", "where", "when", "how", "why",
        "does", "did", "do", "is", "are", "was", "were", "be", "been", "being",
        "and", "or", "but", "for", "with", "from", "into", "about", "there",
        "here", "code", "file", "files", "repo", "repository", "project",
        "codebase", "function", "class", "method", "please", "explain", "show",
        "tell", "find", "give", "used", "use", "using", "can", "you", "your",
        "have", "has", "get", "set", "all", "any", "some", "main", "work",
        "works", "handle", "handles", "implement", "implemented", "logic",
    }
)


class IntentClassifier:
    """Stateless intent detector + query rewriter."""

    def classify(self, question: str) -> QueryIntent:
        """
        Return the best-matching :class:`QueryIntent` for ``question``.

        Scoring: each keyword hit for an intent adds to that intent's score,
        weighted by keyword length so multi-word phrases (stronger signals)
        outweigh single tokens. Ties and no-match fall back to IMPLEMENTATION,
        the safest default for a code repository ("show me where X is").
        """
        q = question.lower()
        scores: dict[QueryIntent, float] = {}
        for intent, keywords in _INTENT_KEYWORDS.items():
            score = 0.0
            for kw in keywords:
                if kw in q:
                                                                          
                    score += 1.0 + 0.25 * kw.count(" ")
            if score:
                scores[intent] = score

        if not scores:
            return QueryIntent.IMPLEMENTATION

                                                                                
                                                                               
                                                                               
                                                                                
                                                                              
        specific = {i: s for i, s in scores.items() if i not in _GENERIC_INTENTS}
        pool = specific or scores
        best = max(pool.items(), key=lambda kv: (kv[1], -_TIE_BREAK_ORDER.index(kv[0])))
        return best[0]

    def build_search_query(self, question: str, intent: QueryIntent) -> str:
        """
        Return the *internal* embedding query: the original question plus
        intent-specific expansion vocabulary. Never shown to the user.

        For GENERAL_PROGRAMMING we leave the question untouched (there's no
        repository-specific vocabulary to steer toward).
        """
        expansion = _INTENT_EXPANSIONS.get(intent, "")
        if not expansion:
            return question
        return f"{question}\n{expansion}"

    def salient_terms(self, question: str) -> list[str]:
        """
        Extract lowercased content tokens from the question for filename /
        folder / symbol matching in the reranker (Problem 3, implementation
        questions). Stop-words and very short tokens are dropped.
        """
        terms = []
        seen: set[str] = set()
        for match in _WORD_RE.finditer(question.lower()):
            token = match.group(0)
            if token in _STOPWORDS or token in seen:
                continue
            seen.add(token)
            terms.append(token)
        return terms


                                                                           
_GENERIC_INTENTS = frozenset({QueryIntent.IMPLEMENTATION, QueryIntent.GENERAL_PROGRAMMING})

                                                                              
_TIE_BREAK_ORDER: list[QueryIntent] = [
    QueryIntent.REPOSITORY_OVERVIEW,
    QueryIntent.AUTHENTICATION,
    QueryIntent.DATABASE,
    QueryIntent.API,
    QueryIntent.CONFIGURATION,
    QueryIntent.TESTING,
    QueryIntent.DEPLOYMENT,
    QueryIntent.CODE_GENERATION,
    QueryIntent.ARCHITECTURE,
    QueryIntent.GENERAL_PROGRAMMING,
    QueryIntent.IMPLEMENTATION,
]
