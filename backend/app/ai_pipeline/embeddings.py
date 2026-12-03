"""Local, free embeddings via sentence-transformers (no OpenAI key required)."""

from __future__ import annotations

from functools import lru_cache

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _model():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "sentence-transformers is not installed. Install it "
            "(pip install sentence-transformers) to use the RAG embedding path."
        ) from exc
    return SentenceTransformer(EMBEDDING_MODEL)


def generate_embeddings(chunks: list[dict]) -> list[list[float]]:
    """Convert document chunks into 384-dimensional embeddings."""
    if not chunks:
        return []

    texts = [chunk["text"] for chunk in chunks]
    embeddings = _model().encode(texts, normalize_embeddings=True)
    return embeddings.tolist()
