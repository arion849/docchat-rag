"""Local embedding wrapper (ChromaDB built-in ONNX MiniLM).

Uses chromadb's bundled ONNX embedding function (all-MiniLM-L6-v2 running on
onnxruntime) — no torch/sentence-transformers dependency. The model (~80MB)
is downloaded on first use and cached locally. Runs on CPU, no API cost.
"""

from functools import lru_cache

from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2


@lru_cache
def get_embedder() -> ONNXMiniLM_L6_V2:
    """Lazily create and cache the ONNX embedding function."""
    return ONNXMiniLM_L6_V2()


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return an embedding vector for each input text."""
    embedder = get_embedder()
    return [[float(value) for value in vector] for vector in embedder(texts)]
