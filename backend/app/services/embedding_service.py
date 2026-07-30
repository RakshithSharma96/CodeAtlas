"""
EmbeddingService — generates BAAI/BGE embeddings for code chunks.

Milestone 7: The embedding backend is now configurable via the
``EMBEDDING_BACKEND`` environment variable:

  EMBEDDING_BACKEND=fastembed           (default) ONNX Runtime — fast, no PyTorch
  EMBEDDING_BACKEND=sentence-transformers        PyTorch fallback

Both backends implement the ``EmbeddingBackend`` protocol and return identical
``list[list[float]]`` vectors for the same inputs, so swapping backends does
NOT require re-indexing existing Qdrant collections.

Backend details
---------------
FastEmbed (default)
    Uses ``fastembed.TextEmbedding``, which downloads a quantised ONNX model
    from HuggingFace Hub the first time it is loaded, then runs inference via
    ONNX Runtime on CPU.  No PyTorch dependency at runtime.  Typically 2–4×
    faster than the PyTorch backend on CPU-only machines.

SentenceTransformers (fallback)
    The original ``sentence_transformers.SentenceTransformer`` backend.
    Useful if you need exact parity with an existing deployment or require
    GPU support.

Both backends share
    - Lazy singleton model loading (thread-safe double-checked locking).
    - Content-hash deduplication (identical texts embedded once, vector
      fanned out to all duplicates).
    - ``EMBEDDING_BATCH_SIZE`` batch-size setting.
    - ``EMBEDDING_DIMENSION`` validation warning.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from typing import Protocol, runtime_checkable

from app.core.config import settings
from app.services.parsing.chunker import CodeChunk

logger = logging.getLogger(__name__)


                                                                             
                  
                                                                             

@runtime_checkable
class EmbeddingBackend(Protocol):
    """Minimal interface shared by both embedding backends."""

    def encode(self, texts: list[str], batch_size: int) -> list[list[float]]:
        """Return one float vector per text, in the same order."""
        ...


                                                                             
                                   
                                                                             

_fastembed_model = None
_fastembed_lock = threading.Lock()


def _get_fastembed_backend() -> "FastEmbedBackend":
    global _fastembed_model
    if _fastembed_model is None:
        with _fastembed_lock:
            if _fastembed_model is None:
                _fastembed_model = FastEmbedBackend()
    return _fastembed_model


class FastEmbedBackend:
    """
    ONNX-based embedding via ``fastembed.TextEmbedding``.

    The model is downloaded to the HuggingFace cache on first use and
    then loaded from disk on subsequent restarts (no re-download).
    """

    def __init__(self) -> None:
        from fastembed import TextEmbedding                               

        t0 = time.monotonic()
        logger.info(
            "Loading FastEmbed model %s (ONNX Runtime) …", settings.EMBEDDING_MODEL_NAME
        )
        self._model = TextEmbedding(
            model_name=settings.EMBEDDING_MODEL_NAME,
            threads=settings.EMBEDDING_ONNX_THREADS,
        )
        elapsed = time.monotonic() - t0
        logger.info(
            "FastEmbed model loaded in %.2fs (backend=fastembed model=%s)",
            elapsed,
            settings.EMBEDDING_MODEL_NAME,
        )

    def encode(self, texts: list[str], batch_size: int) -> list[list[float]]:
                                                                            
        vectors = list(
            self._model.embed(texts, batch_size=batch_size)
        )
                                                                             
        return [v.tolist() for v in vectors]


                                                                             
                                                 
                                                                             

_st_model = None
_st_lock = threading.Lock()


def _get_st_backend() -> "SentenceTransformersBackend":
    global _st_model
    if _st_model is None:
        with _st_lock:
            if _st_model is None:
                _st_model = SentenceTransformersBackend()
    return _st_model


class SentenceTransformersBackend:
    """PyTorch-based embedding via ``sentence_transformers.SentenceTransformer``."""

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer                 

        t0 = time.monotonic()
        logger.info(
            "Loading SentenceTransformer model %s (PyTorch) …",
            settings.EMBEDDING_MODEL_NAME,
        )
        self._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
        elapsed = time.monotonic() - t0
        logger.info(
            "SentenceTransformer model loaded in %.2fs (backend=sentence-transformers model=%s)",
            elapsed,
            settings.EMBEDDING_MODEL_NAME,
        )

    def encode(self, texts: list[str], batch_size: int) -> list[list[float]]:
        import numpy as np                 

        vectors = self._model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return [v.tolist() for v in vectors]


                                                                             
                 
                                                                             

def _get_backend() -> EmbeddingBackend:
    backend_name = settings.EMBEDDING_BACKEND.lower().strip()
    if backend_name == "fastembed":
        return _get_fastembed_backend()
    elif backend_name in ("sentence-transformers", "sentence_transformers"):
        return _get_st_backend()
    else:
        logger.warning(
            "Unknown EMBEDDING_BACKEND=%r — falling back to fastembed.", backend_name
        )
        return _get_fastembed_backend()


                                                                             
         
                                                                             

def _hash_text(text: str) -> str:
    """Stable content hash used to collapse identical chunk texts before embedding."""
    return hashlib.sha1(text.encode("utf-8", errors="replace")).hexdigest()


                                                                             
            
                                                                             

class EmbeddedChunk:
    """A ``CodeChunk`` paired with its embedding vector."""

    __slots__ = ("chunk", "vector")

    def __init__(self, chunk: CodeChunk, vector: list[float]) -> None:
        self.chunk = chunk
        self.vector = vector


class EmbeddingService:
    """
    Generates embeddings for code chunks.

    Delegates to the configured backend (FastEmbed or SentenceTransformers).
    Deduplicates identical chunk texts so each unique string is embedded
    exactly once per indexing run, regardless of how many chunks share it.
    """

    def embed_chunks(self, chunks: list[CodeChunk]) -> tuple[list[EmbeddedChunk], dict]:
        """
        Embed ``chunks`` and return ``(embedded_chunks, stats)``.

        ``stats`` is a dict suitable for inclusion in the performance report::

            {
                "chunks_total": int,
                "chunks_unique": int,
                "chunks_deduped": int,
                "embed_seconds": float,
                "chunks_per_sec": float,
                "backend": str,
                "model": str,
            }
        """
        if not chunks:
            return [], {
                "chunks_total": 0, "chunks_unique": 0, "chunks_deduped": 0,
                "embed_seconds": 0.0, "chunks_per_sec": 0.0,
                "backend": settings.EMBEDDING_BACKEND,
                "model": settings.EMBEDDING_MODEL_NAME,
            }

                                                                             
        unique_texts: list[str] = []
        text_to_index: dict[str, int] = {}
        chunk_vector_index: list[int] = []
        for chunk in chunks:
            key = _hash_text(chunk.text)
            idx = text_to_index.get(key)
            if idx is None:
                idx = len(unique_texts)
                text_to_index[key] = idx
                unique_texts.append(chunk.text)
            chunk_vector_index.append(idx)

        duplicate_count = len(chunks) - len(unique_texts)
        batch_size = max(1, settings.EMBEDDING_BATCH_SIZE)
        import math
        total_batches = math.ceil(len(unique_texts) / batch_size)

        logger.info(
            "Embedding %d chunks (%d unique, %d deduped) in %d batch(es) "
            "× %d — backend=%s model=%s",
            len(chunks),
            len(unique_texts),
            duplicate_count,
            total_batches,
            batch_size,
            settings.EMBEDDING_BACKEND,
            settings.EMBEDDING_MODEL_NAME,
        )

                                                                             
        backend = _get_backend()
        t0 = time.monotonic()
        vector_lists = backend.encode(unique_texts, batch_size=batch_size)
        embed_seconds = time.monotonic() - t0
        chunks_per_sec = len(unique_texts) / embed_seconds if embed_seconds > 0 else 0.0

                                                                             
        if vector_lists and len(vector_lists[0]) != settings.EMBEDDING_DIMENSION:
            logger.warning(
                "Embedding dimension mismatch: model produced %d, "
                "settings.EMBEDDING_DIMENSION is %d.",
                len(vector_lists[0]),
                settings.EMBEDDING_DIMENSION,
            )

                                                                             
        embedded = [
            EmbeddedChunk(chunk=chunk, vector=vector_lists[chunk_vector_index[i]])
            for i, chunk in enumerate(chunks)
        ]

        stats = {
            "chunks_total": len(chunks),
            "chunks_unique": len(unique_texts),
            "chunks_deduped": duplicate_count,
            "embed_seconds": embed_seconds,
            "chunks_per_sec": chunks_per_sec,
            "backend": settings.EMBEDDING_BACKEND,
            "model": settings.EMBEDDING_MODEL_NAME,
        }
        return embedded, stats

    def embed_text(self, text: str) -> list[float]:
        """
        Embed a single text string and return a plain ``list[float]``.

        Used at query time (e.g. embedding a chat question) so the resulting
        vector is in the same space as the chunk vectors stored in Qdrant.
        Reuses the same lazily-loaded backend singleton as ``embed_chunks``.
        """
        backend = _get_backend()
        vectors = backend.encode([text], batch_size=1)
        return vectors[0]
