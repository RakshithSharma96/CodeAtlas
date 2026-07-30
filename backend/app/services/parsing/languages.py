"""
Language detection + tree-sitter `Language`/`Query` wiring.

Milestone 3 starts with the languages called out in NEXT_TASK.md: Python and
JS/TS. Any file extension not listed in `EXTENSION_TO_LANGUAGE` is treated as
"unsupported" and skipped gracefully by the parser (it still reaches the
chunker's fixed-size fallback, it just never goes through tree-sitter).

Adding a new language later is a matter of:
  1. `pip install tree-sitter-<lang>`
  2. Add its extension(s) to `EXTENSION_TO_LANGUAGE`
  3. Add a loader entry to `_LANGUAGE_LOADERS` and a query to `_UNIT_QUERIES`
No other file in the pipeline needs to change.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

from tree_sitter import Language, Query

logger = logging.getLogger(__name__)


                                                                         
EXTENSION_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
}


def detect_language(file_name: str) -> str | None:
    """Return the canonical language name for a file name, or None if unsupported."""
    for ext, language in EXTENSION_TO_LANGUAGE.items():
        if file_name.endswith(ext):
            return language
    return None


@dataclass(frozen=True)
class LanguageSpec:
    """Everything the parser needs for one tree-sitter-supported language."""

    language: Language
                                                                           
                                                            
    unit_query: Query


def _load_python() -> LanguageSpec:
    import tree_sitter_python as tsp

    language = Language(tsp.language())
    query = Query(
        language,
        """
        (function_definition) @function
        (class_definition) @class
        """,
    )
    return LanguageSpec(language=language, unit_query=query)


def _load_javascript() -> LanguageSpec:
    import tree_sitter_javascript as tsjs

    language = Language(tsjs.language())
    query = Query(
        language,
        """
        (function_declaration) @function
        (generator_function_declaration) @function
        (class_declaration) @class
        (method_definition) @method
        """,
    )
    return LanguageSpec(language=language, unit_query=query)


def _load_typescript() -> LanguageSpec:
    import tree_sitter_typescript as tsts

    language = Language(tsts.language_typescript())
    query = Query(
        language,
        """
        (function_declaration) @function
        (class_declaration) @class
        (method_definition) @method
        (interface_declaration) @interface
        """,
    )
    return LanguageSpec(language=language, unit_query=query)


def _load_tsx() -> LanguageSpec:
    import tree_sitter_typescript as tsts

    language = Language(tsts.language_tsx())
    query = Query(
        language,
        """
        (function_declaration) @function
        (class_declaration) @class
        (method_definition) @method
        (interface_declaration) @interface
        """,
    )
    return LanguageSpec(language=language, unit_query=query)


_LANGUAGE_LOADERS = {
    "python": _load_python,
    "javascript": _load_javascript,
    "typescript": _load_typescript,
    "tsx": _load_tsx,
}


@lru_cache(maxsize=None)
def get_language_spec(language: str) -> LanguageSpec | None:
    """
    Lazily load + cache the `Language`/`Query` pair for a canonical language
    name. Returns None if the language has no tree-sitter grammar wired up
    (should not normally happen for anything `detect_language` returns, but
    guarded defensively).
    """
    loader = _LANGUAGE_LOADERS.get(language)
    if loader is None:
        return None
    try:
        return loader()
    except Exception:                                                                   
        logger.exception("Failed to load tree-sitter grammar for %s", language)
        return None
