"""
CodeChunker — turns `ParsedFile`s into `CodeChunk`s ready for embedding.

Chunking strategy:
  - If tree-sitter extracted units (functions/classes/methods), chunk by
    those units so a chunk never straddles a function/class boundary.
  - A unit larger than `MAX_CHUNK_CHARS` is further split into line-window
    sub-chunks (e.g. a very large class) rather than embedded as one
    oversized blob.
  - If a file has no units (unsupported language, or tree-sitter found
    nothing), fall back to fixed-size line-window chunking over the whole
    file so no file is silently dropped from the index.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.parsing.tree_sitter_parser import ParsedFile

                                                                            
                                                                          
MAX_CHUNK_CHARS = 4000

                                                                 
_FALLBACK_WINDOW_LINES = 60

                                                                                
                                                                          
                                                                            
                               
_FALLBACK_OVERLAP_LINES = 10

                                                                            
                                                                      
                                                                              
                                                                           
                                                             
_MIN_CHUNK_CHARS = 24


@dataclass
class CodeChunk:
    """A single unit of text about to be embedded + stored in Qdrant."""

    text: str
    file_path: str
    language: str | None
    chunk_type: str                                                                              
    chunk_index: int                                  
    start_line: int
    end_line: int


class CodeChunker:
    """Chunks a list of `ParsedFile`s into `CodeChunk`s."""

    def chunk_files(self, parsed_files: list[ParsedFile]) -> list[CodeChunk]:
        chunks: list[CodeChunk] = []
        for parsed_file in parsed_files:
            chunks.extend(self._chunk_file(parsed_file))
        return chunks

                                                                        

    def _chunk_file(self, parsed_file: ParsedFile) -> list[CodeChunk]:
        if parsed_file.units:
            chunks = self._chunk_by_units(parsed_file)
        else:
            chunks = self._chunk_by_fallback(parsed_file)
        return self._drop_tiny_chunks(chunks)

    @staticmethod
    def _drop_tiny_chunks(chunks: list[CodeChunk]) -> list[CodeChunk]:
        """
        Remove low-value fragment chunks (Milestone 6, Problem 9), but never
        drop a file to zero chunks — if everything is tiny, keep the single
        largest chunk so the file still contributes to the index.
        """
        if not chunks:
            return chunks
        kept = [c for c in chunks if len(c.text.strip()) >= _MIN_CHUNK_CHARS]
        if kept:
            return kept
        return [max(chunks, key=lambda c: len(c.text.strip()))]

    def _chunk_by_units(self, parsed_file: ParsedFile) -> list[CodeChunk]:
        chunks: list[CodeChunk] = []
        index = 0
        for unit in parsed_file.units:
            if not unit.text.strip():
                continue
            if len(unit.text) <= MAX_CHUNK_CHARS:
                chunks.append(
                    CodeChunk(
                        text=unit.text,
                        file_path=parsed_file.relative_path,
                        language=parsed_file.language,
                        chunk_type=unit.type,
                        chunk_index=index,
                        start_line=unit.start_line,
                        end_line=unit.end_line,
                    )
                )
                index += 1
            else:
                for sub_text, sub_start, sub_end in self._split_large_text(
                    unit.text, unit.start_line
                ):
                    chunks.append(
                        CodeChunk(
                            text=sub_text,
                            file_path=parsed_file.relative_path,
                            language=parsed_file.language,
                            chunk_type=f"{unit.type}_part",
                            chunk_index=index,
                            start_line=sub_start,
                            end_line=sub_end,
                        )
                    )
                    index += 1
        return chunks

    def _chunk_by_fallback(self, parsed_file: ParsedFile) -> list[CodeChunk]:
        lines = parsed_file.source_text.splitlines()
        if not lines:
            return []

        chunks: list[CodeChunk] = []
        index = 0
                                                                             
                                                                        
        stride = max(1, _FALLBACK_WINDOW_LINES - _FALLBACK_OVERLAP_LINES)
        for start in range(0, len(lines), stride):
                                                                              
                                                                 
            if start > 0 and (start - stride) + _FALLBACK_WINDOW_LINES >= len(lines):
                break
            window = lines[start : start + _FALLBACK_WINDOW_LINES]
            text = "\n".join(window)
            if not text.strip():
                continue
                                                                            
                                                                          
            for sub_text, offset in self._split_text_by_chars(text):
                chunks.append(
                    CodeChunk(
                        text=sub_text,
                        file_path=parsed_file.relative_path,
                        language=parsed_file.language,
                        chunk_type="file_fallback",
                        chunk_index=index,
                        start_line=start + 1,
                        end_line=min(start + len(window), len(lines)),
                    )
                )
                index += 1
        return chunks

                                                                        

    def _split_large_text(self, text: str, start_line: int) -> list[tuple[str, int, int]]:
        """Split a large unit's text into line-window sub-chunks with line numbers."""
        lines = text.splitlines()
        result: list[tuple[str, int, int]] = []
        window_lines = max(1, _FALLBACK_WINDOW_LINES)
        for i in range(0, len(lines), window_lines):
            window = lines[i : i + window_lines]
            sub_text = "\n".join(window)
            if not sub_text.strip():
                continue
            sub_start = start_line + i
            sub_end = start_line + i + len(window) - 1
            for chunk_text, _ in self._split_text_by_chars(sub_text):
                result.append((chunk_text, sub_start, sub_end))
        return result

    def _split_text_by_chars(self, text: str) -> list[tuple[str, int]]:
        """Last-resort split purely by character budget, for pathological single lines."""
        if len(text) <= MAX_CHUNK_CHARS:
            return [(text, 0)]
        return [
            (text[i : i + MAX_CHUNK_CHARS], i) for i in range(0, len(text), MAX_CHUNK_CHARS)
        ]
