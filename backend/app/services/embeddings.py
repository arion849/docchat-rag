"""Local embedding wrapper (ChromaDB built-in ONNX MiniLM).

Uses chromadb's bundled ONNX embedding function (all-MiniLM-L6-v2 running on
onnxruntime) — no torch/sentence-transformers dependency. The model (~80MB)
is downloaded on first use and cached locally. Runs on CPU, no API cost.
"""

from functools import lru_cache
from threading import Lock

from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from app.config import settings

# Endpoints run in a threadpool. One embedding job at a time avoids loading
# the model twice and keeps peak memory to a single batch.
_lock = Lock()


@lru_cache
def get_embedder() -> ONNXMiniLM_L6_V2:
    """Lazily create and cache the ONNX embedding function."""
    return ONNXMiniLM_L6_V2()


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return an embedding vector for each input text."""
    size = settings.embedding_batch_size
    vectors: list[list[float]] = []
    for i in range(0, len(texts), size):
        # Locked per batch, so a question isn't stuck behind a whole upload.
        with _lock:
            batch = get_embedder()(texts[i : i + size])
        vectors.extend([float(value) for value in vector] for vector in batch)
    return vectors
