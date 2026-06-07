"""ChromaDB persistent vector store wrapper.

Encapsulates all Chroma access so the rest of the app never touches the
client directly. Data persists to settings.chroma_persist_dir.
"""

from functools import lru_cache

from app.config import settings


@lru_cache
def get_collection():
    """Return (creating if needed) the persistent Chroma collection.

    TODO:
        import chromadb
        client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        return client.get_or_create_collection(settings.chroma_collection)
    """
    raise NotImplementedError


def add_chunks(
    document_id: str,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:
    """Persist chunks + embeddings + metadata for one document.

    TODO:
        - ids: f"{document_id}:{i}"
        - metadatas: {"document_id": ..., "chunk_index": i}
    """
    raise NotImplementedError


def query_chunks(
    query_embedding: list[float],
    top_k: int = settings.top_k,
    document_id: str | None = None,
) -> list[dict]:
    """Return the top-k most similar chunks, optionally scoped to one doc.

    TODO:
        - Use a `where` filter on document_id when provided.
        - Return dicts shaped like SourceChunk (text, score, chunk_index, ...).
    """
    raise NotImplementedError
