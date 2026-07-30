"""
FileClassifier — infers a lightweight *structural role* for each source file
from its path alone (filename + folder), with NO LLM involvement.

This is the backbone of "repository understanding" (Milestone 6). Two consumers
use it:

  1. ``RepositoryIndexer`` — builds a compact structural repository map during
     indexing and tags every Qdrant point with its file's category, so a
     repository can be understood even with no README, comments, or docs
     (Problem 6, Problem 13).
  2. ``ChunkReranker`` — combined with the detected query intent, boosts the
     files that actually answer a question (README/entrypoints for overview,
     ``auth.py`` for authentication, ``models.py`` for database, routes for
     API, …) and penalizes noise (lockfiles, CI, generated files)
     (Problem 1, Problem 3).

Everything here is pure/deterministic path heuristics. It never reads file
*contents* and never calls an LLM, matching the project constraint that
indexing must not use an LLM.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import Enum


class FileCategory(str, Enum):
    """Structural role of a file, inferred from its path."""

    README = "readme"
    DOCS = "docs"
    ENTRYPOINT = "entrypoint"
    PROJECT_DESCRIPTOR = "project_descriptor"                                     
    CONFIG = "config"
    AUTH = "auth"
    DATABASE = "database"
    API = "api"
    SERVICE = "service"
    MODEL = "model"
    TEST = "test"
    CI = "ci"
    LOCKFILE = "lockfile"
    GENERATED = "generated"
    SOURCE = "source"                                                         


                                                                        
                                                                           
                                                                          
                                                                      
                                                                        

                                                                
_README_BASENAMES = ("readme.md", "readme.rst", "readme.txt", "readme.markdown", "readme")

                                                                        
                                                                               
                                                                             
_META_BASENAME_STEMS = (
    "contributing",
    "code_of_conduct",
    "code-of-conduct",
    "license",
    "licence",
    "changelog",
    "changes",
    "history",
    "authors",
    "contributors",
    "security",
    "notice",
    "copying",
)

                                                                      
                                                   
_PROJECT_DESCRIPTOR_BASENAMES = (
    "package.json",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "composer.json",
    "gemfile",
    "requirements.txt",
)

                                               
_ENTRYPOINT_BASENAMES = (
    "main.py",
    "app.py",
    "__main__.py",
    "manage.py",
    "wsgi.py",
    "asgi.py",
    "server.py",
    "index.js",
    "index.ts",
    "main.js",
    "main.ts",
    "main.go",
    "main.rs",
    "index.php",
    "server.js",
    "server.ts",
    "cli.py",
)

                                                                           
_LOCKFILE_BASENAMES = (
    "uv.lock",
    "poetry.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
    "pipfile.lock",
    "go.sum",
)

                                                                 
_GENERATED_SUBSTRINGS = (
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".generated.",
    "_pb2.py",
    ".pb.go",
    ".g.dart",
    "migrations/",                                            
    "/dist/",
    "/build/",
    "/vendor/",
    "/__generated__/",
)

                                       
_AUTH_SUBSTRINGS = (
    "auth",
    "jwt",
    "login",
    "logout",
    "security",
    "oauth",
    "password",
    "credential",
    "permission",
    "token",
)

                                 
_DATABASE_SUBSTRINGS = (
    "database",
    "models",
    "model.",
    "schema",
    "orm",
    "repository",
    "repositories",
    "entity",
    "entities",
    "dao",
    "migration",
    "/db/",
    "db.",
    "query",
    "queries",
)

                             
_API_SUBSTRINGS = (
    "route",
    "router",
    "controller",
    "endpoint",
    "/api/",
    "/views/",
    "view.",
    "views.",
    "handler",
    "resource",
    "urls.",
    "urls/",
)

                                   
_SERVICE_SUBSTRINGS = (
    "service",
    "/services/",
    "manager",
    "provider",
    "usecase",
    "use_case",
    "/core/",
    "/domain/",
    "/lib/",
)

                 
_CONFIG_SUBSTRINGS = (
    "config",
    "settings",
    ".env",
    "/conf/",
)
_CONFIG_EXTENSIONS = (".ini", ".cfg", ".toml", ".yaml", ".yml", ".env")

               
_DOCS_SUBSTRINGS = ("/docs/", "/doc/", "documentation")
_DOCS_EXTENSIONS = (".rst", ".md", ".mdx", ".adoc")

               
_TEST_SUBSTRINGS = (
    "test_",
    "_test.",
    ".test.",
    ".spec.",
    "/tests/",
    "/test/",
    "/__tests__/",
    "/spec/",
    "conftest.py",
    "fixture",
    "/e2e/",
)

                             
_CI_SUBSTRINGS = (
    ".github/",
    ".gitlab",
    ".circleci",
    "jenkinsfile",
    "azure-pipelines",
    ".travis",
    "pull_request_template",
    "issue_template",
    "codeowners",
    "dependabot",
    "workflow",
)


def _normalize(relative_path: str) -> tuple[str, str]:
    """Return ``(lowercased_full_path, basename)`` with forward slashes."""
    lowered = relative_path.replace("\\", "/").lower()
    basename = lowered.rsplit("/", 1)[-1]
    return lowered, basename


def classify_path(relative_path: str) -> FileCategory:
    """
    Infer the structural :class:`FileCategory` of a file from its path.

    Deterministic and content-free — safe to call at index time (per chunk)
    and at query time (per search hit) with identical results, which is what
    lets the reranker recompute categories for collections indexed before
    this field existed.
    """
    path, base = _normalize(relative_path)

                                                 
    if base in _README_BASENAMES:
        return FileCategory.README
    if base in _LOCKFILE_BASENAMES:
        return FileCategory.LOCKFILE
    if base in _PROJECT_DESCRIPTOR_BASENAMES:
        return FileCategory.PROJECT_DESCRIPTOR
    if base in _ENTRYPOINT_BASENAMES:
        return FileCategory.ENTRYPOINT

                                                                 
    base_stem = base.rsplit(".", 1)[0]
    if base_stem in _META_BASENAME_STEMS:
        return FileCategory.CI

                                                                              
                                                       
    if any(sub in path for sub in _CI_SUBSTRINGS):
        return FileCategory.CI
    if any(sub in path for sub in _GENERATED_SUBSTRINGS):
        return FileCategory.GENERATED
    if any(sub in path for sub in _TEST_SUBSTRINGS):
        return FileCategory.TEST

                                        
    if any(sub in path for sub in _DOCS_SUBSTRINGS):
        return FileCategory.DOCS

                                                                               
                                                                          
    if any(sub in path for sub in _AUTH_SUBSTRINGS):
        return FileCategory.AUTH
                                                                               
                                                                     
    if any(sub in path for sub in _API_SUBSTRINGS):
        return FileCategory.API
    if any(sub in path for sub in _DATABASE_SUBSTRINGS):
        return FileCategory.DATABASE
    if any(sub in path for sub in _SERVICE_SUBSTRINGS):
        return FileCategory.SERVICE

                                                                               
                                                                        
    if any(sub in path for sub in _CONFIG_SUBSTRINGS) or path.endswith(_CONFIG_EXTENSIONS):
        return FileCategory.CONFIG

                                                                          
    if path.endswith(_DOCS_EXTENSIONS):
        return FileCategory.DOCS

    return FileCategory.SOURCE


                                                                        
                                                              
                                                                        

                                                                          
_MODEL_ROLE_DIRS = ("src", "app", "lib", "core", "internal", "pkg")


@dataclass
class RepositoryMap:
    """A compact, JSON-serializable structural summary of a repository."""

    total_files: int
    category_counts: dict[str, int]
    has_readme: bool
    entrypoints: list[str]
    top_packages: list[str]
    primary_language: str | None

    def to_dict(self) -> dict:
        return {
            "total_files": self.total_files,
            "category_counts": self.category_counts,
            "has_readme": self.has_readme,
            "entrypoints": self.entrypoints,
            "top_packages": self.top_packages,
            "primary_language": self.primary_language,
        }


def _top_level_package(relative_path: str) -> str | None:
    """Return the first meaningful directory segment of a path, or None."""
    parts = relative_path.replace("\\", "/").split("/")
    if len(parts) < 2:
        return None
    head = parts[0]
    if head.startswith(".") or head in {"", "tests", "test", "docs"}:
        return None
    return head


def build_repository_map(
    file_paths: list[str],
    primary_language: str | None = None,
    *,
    max_entrypoints: int = 10,
    max_packages: int = 8,
) -> RepositoryMap:
    """
    Build a :class:`RepositoryMap` from the list of a repository's file paths.

    Pure structural inference — no file contents, no LLM. Used by the indexer
    to persist a small metadata blob that helps future retrieval reason about
    a repository even when it lacks documentation (Problem 13).
    """
    category_counts: Counter[str] = Counter()
    entrypoints: list[str] = []
    package_counts: Counter[str] = Counter()
    has_readme = False

    for path in file_paths:
        category = classify_path(path)
        category_counts[category.value] += 1

        if category is FileCategory.README:
            has_readme = True
        if category is FileCategory.ENTRYPOINT and len(entrypoints) < max_entrypoints:
            entrypoints.append(path)

        pkg = _top_level_package(path)
        if pkg is not None:
            package_counts[pkg] += 1

    top_packages = [pkg for pkg, _ in package_counts.most_common(max_packages)]

    return RepositoryMap(
        total_files=len(file_paths),
        category_counts=dict(category_counts),
        has_readme=has_readme,
        entrypoints=entrypoints,
        top_packages=top_packages,
        primary_language=primary_language,
    )
