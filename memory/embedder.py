# memory/embedder.py
"""Thin wrapper around sentence-transformers so the model loads once."""
from functools import lru_cache
from config.settings import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    print(f"[Embedder] Loading model: {EMBEDDING_MODEL}")
    return SentenceTransformer(EMBEDDING_MODEL)


def embed(text: str) -> list[float]:
    if not text or not text.strip():
        text = "general"
    return _model().encode(text, normalize_embeddings=True).tolist()
