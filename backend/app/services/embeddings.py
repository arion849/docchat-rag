"""Local embedding model wrapper (sentence-transformers).

Loads the model once and reuses it. Runs on CPU, no API cost.
"""

from functools import lru_cache

from app.config import settings


@lru_cache
def get_embedder():
    """Lazily load and cache the SentenceTransformer model.

    TODO:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(settings.embedding_model)
    """
    raise NotImplementedError


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return an embedding vector for each input text.

    TODO:
        - model = get_embedder()
        - return model.encode(texts, normalize_embeddings=True).tolist()
    """
    raise NotImplementedError
