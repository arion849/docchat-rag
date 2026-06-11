"""ChromaDB persistent vector store wrapper.

Encapsulates all Chroma access so the rest of the app never touches the
client directly. Data persists to settings.chroma_persist_dir.
"""

import time
from functools import lru_cache

import chromadb

from app.config import settings
from app.services.chunking import Chunk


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
    chunks: list[Chunk],
    embeddings: list[list[float]],
    filename: str,
) -> None:
    """Persist chunks + embeddings + position/source metadata for one document."""
    collection = get_collection()
    ingested_at = time.time()
    metadatas: list[dict] = []
    for i, chunk in enumerate(chunks):
        metadata: dict = {
            "document_id": document_id,
            "chunk_index": i,
            "filename": filename,
            "ingested_at": ingested_at,
            "start_char": chunk.start,
        }
        if chunk.page is not None:  # Chroma metadata can't hold None
            metadata["page"] = chunk.page
        metadatas.append(metadata)
    collection.add(
        ids=[f"{document_id}:{i}" for i in range(len(chunks))],
        documents=[chunk.text for chunk in chunks],
        embeddings=embeddings,
        metadatas=metadatas,
    )


def document_chunk_count(document_id: str) -> int:
    """Return how many chunks are stored for a document (0 if none)."""
    collection = get_collection()
    result = collection.get(where={"document_id": document_id}, include=[])
    return len(result["ids"])


def first_chunk_metadata(document_id: str) -> dict | None:
    """Return the metadata of a document's first chunk (None if absent)."""
    collection = get_collection()
    result = collection.get(ids=[f"{document_id}:0"], include=["metadatas"])
    return result["metadatas"][0] if result["ids"] else None


def list_documents() -> list[dict]:
    """Return one entry per ingested document, newest first.

    Aggregates chunk metadata (fine at demo scale — a handful of documents);
    chunks written before filename/ingested_at were stored get fallbacks.
    """
    collection = get_collection()
    result = collection.get(include=["metadatas"])
    documents: dict[str, dict] = {}
    for metadata in result["metadatas"]:
        entry = documents.setdefault(
            metadata["document_id"],
            {
                "document_id": metadata["document_id"],
                "filename": metadata.get("filename", "document"),
                "num_chunks": 0,
                "ingested_at": metadata.get("ingested_at", 0.0),
            },
        )
        entry["num_chunks"] += 1
    ordered = sorted(documents.values(), key=lambda d: d["ingested_at"], reverse=True)
    for entry in ordered:
        del entry["ingested_at"]
    return ordered


def delete_document(document_id: str) -> int:
    """Delete all chunks for a document; return how many were removed."""
    collection = get_collection()
    existing = collection.get(where={"document_id": document_id}, include=[])
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
    return len(existing["ids"])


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
            "filename": metadata.get("filename"),
            # .get(): chunks ingested before position metadata have no page.
            "page": metadata.get("page"),
        }
        for text, metadata, distance in zip(
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
        )
    ]


def get_document_chunks(document_id: str, max_chars: int) -> list[dict]:
    """Return a document's chunks in reading order, up to a character budget."""
    collection = get_collection()
    result = collection.get(
        where={"document_id": document_id},
        include=["documents", "metadatas"],
    )
    ordered = sorted(
        zip(result["documents"], result["metadatas"]),
        key=lambda pair: pair[1]["chunk_index"],
    )
    chunks: list[dict] = []
    used = 0
    for text, metadata in ordered:
        if chunks and used + len(text) > max_chars:
            break
        used += len(text)
        chunks.append(
            {
                "text": text,
                "score": None,  # no similarity ranking in reading order
                "chunk_index": metadata["chunk_index"],
                "document_id": metadata["document_id"],
                "filename": metadata.get("filename"),
                "page": metadata.get("page"),
            }
        )
    return chunks
