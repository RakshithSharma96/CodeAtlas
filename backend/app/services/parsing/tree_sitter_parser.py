"""
TreeSitterParser — walks a workspace directory and parses each supported
source file into meaningful code units (functions/classes/methods).

Milestone 7: Accepts an optional ``IndexingFilter`` so that file-level
filtering (test/docs/binary skipping) is applied at walk time — before any
file is read or parsed — rather than being scattered across multiple callers.
The parser now returns ``(list[ParsedFile], FilterReport)`` so callers can
include per-reason skip counts in performance reports.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from tree_sitter import Node, Parser

from app.services.indexing_filter import Decision, FilterReport, IndexingFilter
from app.services.parsing.languages import detect_language, get_language_spec

logger = logging.getLogger(__name__)

                                                                           
                                                                              
                                                                           
SKIP_DIR_NAMES = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".next",
    ".turbo",
    ".idea",
    ".vscode",
    "target",
    "coverage",
    ".cache",
    ".nuxt",
    ".github",
    "vendor",
}

                                                                           
                                                  
_MAX_FILE_SIZE_BYTES = 1_000_000        


@dataclass
class CodeUnit:
    """A single function/class/method/etc extracted from a syntax tree."""

    type: str                                                                
    name: str
    start_line: int                        
    end_line: int                          
    text: str


@dataclass
class ParsedFile:
    """One source file's parse result, ready for chunking."""

    relative_path: str
    language: str | None                                                       
    source_text: str
    units: list[CodeUnit] = field(default_factory=list)


class TreeSitterParser:
    """Walks a workspace directory and parses every source file that passes the filter."""

    def parse_workspace(
        self,
        workspace_path: Path,
        indexing_filter: IndexingFilter | None = None,
    ) -> tuple[list[ParsedFile], FilterReport]:
        """
        Walk ``workspace_path``, apply ``indexing_filter`` (or a default
        permissive filter if None), parse every included file, and return
        ``(parsed_files, filter_report)``.

        The filter is applied **before** any I/O on the file — if a file is
        classified SKIP_*, it is counted in the report but never opened.
        """
        if indexing_filter is None:
                                                                     
            indexing_filter = IndexingFilter(include_tests=True, include_docs=True)

        report = FilterReport()
        parsed_files: list[ParsedFile] = []

        for file_path in self._iter_source_files(workspace_path):
            relative_path = str(file_path.relative_to(workspace_path))
            decision = indexing_filter.classify(relative_path)
            report.record(decision)

            if decision is not Decision.INCLUDE:
                continue

            parsed = self._parse_file(workspace_path, file_path)
            if parsed is not None:
                parsed_files.append(parsed)

        logger.info(
            "Parsed %d source files under %s (%d with tree-sitter units extracted)",
            len(parsed_files),
            workspace_path,
            sum(1 for p in parsed_files if p.units),
        )
        return parsed_files, report

                                                                        

    def _iter_source_files(self, workspace_path: Path):
        for path in sorted(workspace_path.rglob("*")):
            if not path.is_file():
                continue
                                                                          
                                                                        
                                                                        
            if any(
                part in SKIP_DIR_NAMES
                for part in path.relative_to(workspace_path).parts[:-1]
            ):
                continue
            if path.name.startswith("."):
                continue
            try:
                if path.stat().st_size > _MAX_FILE_SIZE_BYTES:
                    continue
            except OSError:
                continue
            yield path

    def _parse_file(self, workspace_path: Path, file_path: Path) -> ParsedFile | None:
        relative_path = str(file_path.relative_to(workspace_path))

        try:
            source_bytes = file_path.read_bytes()
        except OSError:
            logger.warning("Could not read %s, skipping.", relative_path)
            return None

                                                                           
                                                                        
        if b"\x00" in source_bytes[:8192]:
            return None

        try:
            source_text = source_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                source_text = source_bytes.decode("latin-1")
            except UnicodeDecodeError:
                logger.warning("Could not decode %s as text, skipping.", relative_path)
                return None

        if not source_text.strip():
            return None

        language = detect_language(file_path.name)
        if language is None:
            return ParsedFile(
                relative_path=relative_path, language=None, source_text=source_text
            )

        spec = get_language_spec(language)
        if spec is None:
            return ParsedFile(
                relative_path=relative_path, language=language, source_text=source_text
            )

        try:
            parser = Parser(spec.language)
            tree = parser.parse(source_bytes)
            units = self._extract_units(tree.root_node, spec.unit_query, source_bytes)
        except Exception:                
            logger.exception(
                "Tree-sitter failed to parse %s, falling back.", relative_path
            )
            units = []

        return ParsedFile(
            relative_path=relative_path,
            language=language,
            source_text=source_text,
            units=units,
        )

    def _extract_units(self, root_node: Node, unit_query, source_bytes: bytes) -> list[CodeUnit]:
        """
        Run ``unit_query`` over the tree and keep only the outermost matches
        (e.g. a class's own methods are captured too, but they're already
        part of the class's text, so keeping them separately would duplicate
        content in the vector store).
        """
        captures = unit_query.captures(root_node)                               

        all_nodes: list[tuple[Node, str]] = []
        for capture_name, nodes in captures.items():
            for node in nodes:
                all_nodes.append((node, capture_name))

        all_nodes.sort(key=lambda pair: (pair[0].start_byte, -pair[0].end_byte))

        kept: list[tuple[Node, str]] = []
        for node, capture_name in all_nodes:
            if any(
                node.start_byte >= k.start_byte and node.end_byte <= k.end_byte
                for k, _ in kept
            ):
                continue
            kept.append((node, capture_name))

        units: list[CodeUnit] = []
        for node, capture_name in kept:
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                name = source_bytes[name_node.start_byte : name_node.end_byte].decode(
                    "utf-8", errors="replace"
                )
            else:
                name = "<anonymous>"
            text = source_bytes[node.start_byte : node.end_byte].decode(
                "utf-8", errors="replace"
            )
            units.append(
                CodeUnit(
                    type=capture_name,
                    name=name,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    text=text,
                )
            )

        units.sort(key=lambda u: u.start_line)
        return units
