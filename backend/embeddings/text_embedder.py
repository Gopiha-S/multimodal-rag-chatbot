"""
Text embedding for PDF-extracted, link-extracted, and voice-transcript
content. Uses Gemini's embedding API (gemini-embedding-001), same as the
Talent Signal project — consistent embedding provider across projects,
and avoids a separate sentence-transformers model download.

NOTE: gemini-embedding-001 outputs 3072-dimensional vectors (vs. 384 for
the previous MiniLM setup) — see embedding_dims["text"] in config.py.
This means any existing "text" FAISS index built under the old dimension
is now incompatible and must be cleared (delete data/faiss_indices/text.*)
before re-indexing anything.
"""
import numpy as np
from services.gemini_client import embed_content_with_retry
from config import settings


def embed_text(text: str) -> np.ndarray:
    """Single-text embedding — used for one-off queries (e.g. chat retrieval)."""
    result = embed_content_with_retry(
        model=settings.gemini_embedding_model,
        contents=text,
    )
    vec = np.array(result.embeddings[0].values, dtype=np.float32)
    return vec / (np.linalg.norm(vec) + 1e-8)


def embed_texts_batch(texts: list[str]) -> list[np.ndarray]:
    """
    Embed MULTIPLE texts in a single Gemini API call. Use this whenever
    indexing a document's chunks (PDF, link, voice transcript) — looping
    embed_text() once per chunk burns through Gemini's free-tier request
    quota fast (e.g. a 15-chunk PDF = 15 separate rate-limited calls).
    Batching turns that into 1 call regardless of chunk count.
    """
    if not texts:
        return []
    result = embed_content_with_retry(
        model=settings.gemini_embedding_model,
        contents=texts,
    )
    vectors = []
    for emb in result.embeddings:
        vec = np.array(emb.values, dtype=np.float32)
        vectors.append(vec / (np.linalg.norm(vec) + 1e-8))
    return vectors


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Simple sliding-window word chunking."""
    words = text.split()
    chunks = []
    step = chunk_size - overlap
    for i in range(0, len(words), step):
        chunk = " ".join(words[i : i + chunk_size])
        if chunk.strip():
            chunks.append(chunk)
        if i + chunk_size >= len(words):
            break
    return chunks