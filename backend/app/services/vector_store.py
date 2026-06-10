"""ChromaDB persistent vector store wrapper.

Encapsulates all Chroma access so the rest of the app never touches the
client directly. Data persists to settings.chroma_persist_dir.
"""

from functools import lru_cache

import chromadb

from app.config import settings


@lru_cache
def get_collection() -> chromadb.Collection:
    """Return (creating if needed) the persistent Chroma collection."""
    client = chromadb.PersistentClient(
        path=settings.chroma_persist_dir,
        settings=chromadb.Settings(anonymized_telemetry=False),
    )
    return client.get_or_create_collection(
        settings.chroma_collection,
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(
    document_id: str,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:
    """Persist chunks + embeddings + metadata for one document."""
    collection = get_collection()
    collection.add(
        ids=[f"{document_id}:{i}" for i in range(len(chunks))],
        documents=chunks,
        embeddings=embeddings,
        metadatas=[
            {"document_id": document_id, "chunk_index": i}
            for i in range(len(chunks))
        ],
    )


def document_chunk_count(document_id: str) -> int:
    """Return how many chunks are stored for a document (0 if none)."""
    collection = get_collection()
    result = collection.get(where={"document_id": document_id}, include=[])
    return len(result["ids"])


def query_chunks(
    query_embedding: list[float],
    top_k: int = settings.top_k,
    document_id: str | None = None,
) -> list[dict]:
    """Return the top-k most similar chunks, optionally scoped to one doc."""
    collection = get_collection()
    n_results = min(top_k, max(collection.count(), 1))
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where={"document_id": document_id} if document_id else None,
        include=["documents", "metadatas", "distances"],
    )
    return [
        {
            "text": text,
            # Cosine distance -> similarity, so higher = closer (see SourceChunk).
            "score": round(1.0 - distance, 4),
            "chunk_index": metadata["chunk_index"],
            "document_id": metadata["document_id"],
        }
        for text, metadata, distance in zip(
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
        )
    ]
