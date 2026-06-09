"""Local embedding wrapper (ChromaDB built-in ONNX MiniLM).

Uses chromadb's bundled ONNX embedding function (all-MiniLM-L6-v2 running on
onnxruntime) — no torch/sentence-transformers dependency. The model (~80MB)
is downloaded on first use and cached locally. Runs on CPU, no API cost.
"""

from functools import lru_cache

from app.config import settings


@lru_cache
def get_embedder():
    """Lazily create and cache the ONNX embedding function.

    TODO:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
        return ONNXMiniLM_L6_V2()
    """
    raise NotImplementedError


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return an embedding vector for each input text.

    TODO:
        - embedder = get_embedder()
        - return embedder(texts)   # ONNXMiniLM_L6_V2 is callable on list[str]
    """
    raise NotImplementedError
