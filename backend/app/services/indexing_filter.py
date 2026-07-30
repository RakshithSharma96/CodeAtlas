"""
IndexingFilter — decides which files should be parsed and embedded.

This module is the single gate that every file must pass before it enters
the tree-sitter / chunking / embedding pipeline. It replaces the ad-hoc
SKIP_DIR_NAMES checks that were scattered across ZipExtractor and
TreeSitterParser with a unified, production-quality filter that implements
the rules defined in ARCHITECTURE.md § Milestone 7.

Design goals
------------
- Zero file I/O — filtering is purely path-based (path string, stat size
  if already available). No file reads.
- One call per file: `IndexingFilter.classify(relative_path)` → `Decision`.
- A `FilterReport` aggregates counts across all files in a workspace so the
  performance report can print "847 scanned, 412 indexed, 435 skipped".
- Configurable via constructor flags `include_tests` / `include_docs` so
  indexing can be tuned per-repository without touching global settings.

Rule priority (highest to lowest)
----------------------------------
1. ALWAYS-SKIP dirs  (e.g. node_modules, .git, __pycache__, dist)
2. Binary/generated extensions  (e.g. .png, .exe, .pyc)
3. ALWAYS-INCLUDE basenames     (README.md, Dockerfile, pyproject.toml, …)
4. Optional dirs: docs           (skip if include_docs=False)
5. Optional dirs: tests          (skip if include_tests=False)
6. Remaining optional dirs       (examples/, benchmarks/, site/, …)
7. Source extensions             (.py, .ts, .js, .go, .rs, …)
8. Everything else               → SKIP (non-code, non-doc file)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import PurePosixPath


class Decision(str, Enum):
    """What the filter decided for a single file path."""

    INCLUDE = "include"                                 
    SKIP_IGNORED_DIR = "skip_ignored_dir"                                    
    SKIP_BINARY = "skip_binary"                                    
    SKIP_DOCS = "skip_docs"                                                 
    SKIP_TESTS = "skip_tests"                                          
    SKIP_OPTIONAL = "skip_optional"                                          
    SKIP_UNKNOWN = "skip_unknown"                                             


                                                                             
                                                                          
                                  
                                                                             
_ALWAYS_IGNORE_DIRS: frozenset[str] = frozenset({
    ".git",
    ".github",
    ".gitlab",
    "node_modules",
    ".venv",
    "venv",
    "env",
    ".env",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    "dist",
    "build",
    "out",
    "target",                                  
    "coverage",
    ".cache",
    ".next",
    ".nuxt",
    ".turbo",
    ".idea",
    ".vscode",
    "vendor",                               
    "__generated__",
    "generated",
    "migrations",                                                      
    ".vercel",
    ".netlify",
})

                                                                             
                                                                           
                                                                             
                                                                             
_DOCS_DIRS: frozenset[str] = frozenset({
    "docs",
    "doc",
    "documentation",
    "site",                                 
    "wiki",
})

_TEST_DIRS: frozenset[str] = frozenset({
    "tests",
    "test",
    "__tests__",
    "spec",
    "e2e",
    "integration",
    "fixtures",
})

_OTHER_OPTIONAL_DIRS: frozenset[str] = frozenset({
    "examples",
    "example",
    "samples",
    "sample",
    "demo",
    "demos",
    "benchmarks",
    "benchmark",
    "perf",
    "scripts",                                     
    "tools",              
    "hack",                             
})

                                                                             
                                                                
                                                  
                                                                             
_ALWAYS_INCLUDE_BASENAMES: frozenset[str] = frozenset({
                                      
    "readme.md",
    "readme.rst",
    "readme.txt",
    "readme.markdown",
    "readme",
    "architecture.md",
    "contributing.md",
    "contributing.rst",
    "changelog.md",
    "changelog.rst",
                         
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "package.json",
    "cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "gemfile",
    "requirements.txt",
                              
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    ".dockerignore",
})

                                                                             
                                              
                                                                             
_BINARY_EXTENSIONS: frozenset[str] = frozenset({
            
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico",
    ".svg",                                        
    ".tiff", ".tif", ".raw",
               
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
              
    ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar", ".zst",
                            
    ".exe", ".dll", ".so", ".dylib", ".a", ".lib",
    ".pyc", ".pyo", ".class", ".o", ".obj", ".wasm",
           
    ".ttf", ".otf", ".woff", ".woff2", ".eot",
                   
    ".mp3", ".mp4", ".avi", ".mov", ".mkv", ".wav", ".flac", ".ogg",
                
    ".pkl", ".pickle", ".npy", ".npz", ".h5", ".hdf5",
    ".db", ".sqlite", ".sqlite3",
                                           
    ".min.js", ".bundle.js", ".min.css",
                                                           
    ".lock",
})

                                                                             
                                                                           
                                                         
                                                                             
_SOURCE_EXTENSIONS: frozenset[str] = frozenset({
            
    ".py", ".pyi",
                             
    ".js", ".jsx", ".mjs", ".cjs",
    ".ts", ".tsx", ".mts", ".cts",
                       
    ".go", ".rs",
    ".c", ".h", ".cpp", ".cxx", ".cc", ".hpp",
    ".cs",                      
    ".java",
    ".kt", ".kts",                  
    ".swift",
               
    ".rb", ".php", ".pl", ".sh", ".bash", ".zsh", ".fish",
    ".scala", ".clj", ".cljs",
    ".ex", ".exs",                  
    ".erl", ".hrl",                 
    ".hs", ".lhs",                   
    ".lua",
    ".r", ".R",                
    ".dart",
    ".vim", ".lua",
                                                   
    ".toml", ".yaml", ".yml", ".json", ".xml",
    ".env.example", ".env.sample",
    ".graphql", ".gql",
    ".proto",                         
    ".sql",
                                                            
    ".md", ".mdx", ".rst", ".adoc",
                 
    ".tf", ".tfvars",                  
    ".nix",
    ".zig",
})

                                                           
_TEST_FILENAME_PREFIXES: tuple[str, ...] = ("test_", "conftest")
_TEST_FILENAME_SUFFIXES: tuple[str, ...] = (
    "_test.py", "_test.js", "_test.ts",
    ".test.js", ".test.ts", ".test.jsx", ".test.tsx",
    ".spec.js", ".spec.ts", ".spec.jsx", ".spec.tsx",
    "_spec.rb",
)


@dataclass
class FilterReport:
    """Aggregate statistics for one indexing run."""

    scanned: int = 0
    indexed: int = 0
    skip_ignored_dir: int = 0
    skip_binary: int = 0
    skip_docs: int = 0
    skip_tests: int = 0
    skip_optional: int = 0
    skip_unknown: int = 0

    @property
    def skipped(self) -> int:
        return (
            self.skip_ignored_dir
            + self.skip_binary
            + self.skip_docs
            + self.skip_tests
            + self.skip_optional
            + self.skip_unknown
        )

    def record(self, decision: Decision) -> None:
        self.scanned += 1
        if decision is Decision.INCLUDE:
            self.indexed += 1
        elif decision is Decision.SKIP_IGNORED_DIR:
            self.skip_ignored_dir += 1
        elif decision is Decision.SKIP_BINARY:
            self.skip_binary += 1
        elif decision is Decision.SKIP_DOCS:
            self.skip_docs += 1
        elif decision is Decision.SKIP_TESTS:
            self.skip_tests += 1
        elif decision is Decision.SKIP_OPTIONAL:
            self.skip_optional += 1
        else:
            self.skip_unknown += 1

    def summary_line(self) -> str:
        parts = []
        if self.skip_ignored_dir:
            parts.append(f"ignored-dir: {self.skip_ignored_dir:,}")
        if self.skip_binary:
            parts.append(f"binary: {self.skip_binary:,}")
        if self.skip_docs:
            parts.append(f"docs: {self.skip_docs:,}")
        if self.skip_tests:
            parts.append(f"tests: {self.skip_tests:,}")
        if self.skip_optional:
            parts.append(f"optional-dir: {self.skip_optional:,}")
        if self.skip_unknown:
            parts.append(f"no-source-ext: {self.skip_unknown:,}")
        detail = f"  ({' | '.join(parts)})" if parts else ""
        return (
            f"Files scanned : {self.scanned:,}\n"
            f"Files indexed : {self.indexed:,}\n"
            f"Files skipped : {self.skipped:,}{detail}"
        )


class IndexingFilter:
    """
    Classifies each file path as INCLUDE or one of the SKIP_* variants.

    Args:
        include_tests:  If True, test files/dirs are indexed.
        include_docs:   If True, files inside docs/ dirs are indexed.
    """

    def __init__(
        self,
        include_tests: bool = False,
        include_docs: bool = False,
    ) -> None:
        self.include_tests = include_tests
        self.include_docs = include_docs

    def classify(self, relative_path: str) -> Decision:
        """
        Return the indexing decision for a single file.

        ``relative_path`` must use forward slashes and be relative to the
        workspace root (e.g. ``src/app/main.py``).  The path is
        lowercased internally; do NOT lowercase before passing.
        """
                                                            
        norm = relative_path.replace("\\", "/").lower()
        parts = [p for p in norm.split("/") if p]

        if not parts:
            return Decision.SKIP_UNKNOWN

        basename = parts[-1]
        dir_parts = parts[:-1]                             

                                                                             
        if any(p in _ALWAYS_IGNORE_DIRS for p in parts):
            return Decision.SKIP_IGNORED_DIR

                                                                             
                                                                             
        if self._is_binary(basename):
            return Decision.SKIP_BINARY

                                                                             
        if basename in _ALWAYS_INCLUDE_BASENAMES:
            return Decision.INCLUDE

                                                                             
        if any(p in _DOCS_DIRS for p in dir_parts):
            return Decision.INCLUDE if self.include_docs else Decision.SKIP_DOCS

                                                                             
        in_test_dir = any(p in _TEST_DIRS for p in dir_parts)
        is_test_file = (
            basename.startswith(_TEST_FILENAME_PREFIXES)
            or basename.endswith(_TEST_FILENAME_SUFFIXES)
        )
        if in_test_dir or is_test_file:
            return Decision.INCLUDE if self.include_tests else Decision.SKIP_TESTS

                                                                             
        if any(p in _OTHER_OPTIONAL_DIRS for p in dir_parts):
            return Decision.SKIP_OPTIONAL

                                                                             
        if self._has_source_extension(basename):
            return Decision.INCLUDE

                                                                             
        return Decision.SKIP_UNKNOWN

                                                                        

    @staticmethod
    def _is_binary(basename: str) -> bool:
                                                                          
        for ext in (".min.js", ".bundle.js", ".min.css", ".d.ts"):
            if basename.endswith(ext):
                return ext != ".d.ts"                                               
                          
        dot = basename.rfind(".")
        if dot == -1:
            return False
        ext = basename[dot:]
        return ext in _BINARY_EXTENSIONS

    @staticmethod
    def _has_source_extension(basename: str) -> bool:
        dot = basename.rfind(".")
        if dot == -1:
            return False
        ext = basename[dot:]
        return ext in _SOURCE_EXTENSIONS
