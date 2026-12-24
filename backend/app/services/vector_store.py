"""ChromaDB persistent vector store wrapper.

Encapsulates all Chroma access so the rest of the app never touches the
client directly. Data persists to settings.chroma_persist_dir.

Every chunk stores an `owner` (see app/session.py). Reads always go through
`_visible_to`, so a visitor only reaches their own unexpired documents plus
the public sample.
"""

import time
from functools import lru_cache
from threading import Lock

import chromadb

from app.config import settings
from app.services.chunking import Chunk

# Owner of documents every visitor may read (the built-in sample).
PUBLIC_OWNER = "public"

_DELETE_BATCH = 500
_init_lock = Lock()


def get_collection() -> chromadb.Collection:
    """Return (creating if needed) the persistent Chroma collection."""
    # lru_cache alone lets two concurrent first calls both initialise Chroma,
    # and one of them fails.
    with _init_lock:
        return _open_collection()


@lru_cache
def _open_collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(
        path=settings.chroma_persist_dir,
        settings=chromadb.Settings(anonymized_telemetry=False),
    )
    return client.get_or_create_collection(
        settings.chroma_collection,
        metadata={"hnsw:space": "cosine"},
    )


def _expiry_cutoff() -> float:
    return time.time() - settings.document_ttl_hours * 3600


def _visible_to(owner: str, document_id: str | None = None) -> dict:
    """Chroma filter: this owner's unexpired documents, plus public ones."""
    visible = {
        "$or": [
            {"owner": PUBLIC_OWNER},
            {"$and": [{"owner": owner}, {"ingested_at": {"$gt": _expiry_cutoff()}}]},
        ]
    }
    if document_id is None:
        return visible
    return {"$and": [{"document_id": document_id}, visible]}


def add_chunks(
    document_id: str,
    chunks: list[Chunk],
    embeddings: list[list[float]],
    filename: str,
    owner: str,
) -> None:
    """Persist chunks + embeddings + position/source metadata for one document."""
    collection = get_collection()
    ingested_at = time.time()
    metadatas: list[dict] = []
    for i, chunk in enumerate(chunks):
        metadata: dict = {
            "document_id": document_id,
            "chunk_index": i,
            "owner": owner,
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


def list_documents(owner: str) -> list[dict]:
    """Return one entry per document this owner can see, newest first.

    Aggregates chunk metadata (fine at demo scale — a handful of documents).
    """
    collection = get_collection()
    result = collection.get(where=_visible_to(owner), include=["metadatas"])
    documents: dict[str, dict] = {}
    for metadata in result["metadatas"]:
        entry = documents.setdefault(
            metadata["document_id"],
            {
                "document_id": metadata["document_id"],
                "filename": metadata["filename"],
                "num_chunks": 0,
                "is_sample": metadata["owner"] == PUBLIC_OWNER,
                "ingested_at": metadata["ingested_at"],
            },
        )
        entry["num_chunks"] += 1
    ordered = sorted(documents.values(), key=lambda d: d["ingested_at"], reverse=True)
    for entry in ordered:
        del entry["ingested_at"]
    return ordered


def delete_document(document_id: str, owner: str) -> int:
    """Delete one of the owner's documents; return how many chunks went."""
    return _delete_where({"$and": [{"document_id": document_id}, {"owner": owner}]})


def delete_all_chunks(document_id: str) -> int:
    """Delete a document regardless of owner (internal maintenance only)."""
    return _delete_where({"document_id": document_id})


def purge_expired() -> int:
    """Delete every upload older than the retention window."""
    return _delete_where({"ingested_at": {"$lte": _expiry_cutoff()}}, keep_public=True)


def _delete_where(where: dict, keep_public: bool = False) -> int:
    """Delete matching chunks in batches; return how many were removed."""
    collection = get_collection()
    found = collection.get(where=where, include=["metadatas"])
    ids = [
        chunk_id
        for chunk_id, metadata in zip(found["ids"], found["metadatas"])
        if not (keep_public and metadata.get("owner") == PUBLIC_OWNER)
    ]
    for i in range(0, len(ids), _DELETE_BATCH):
        collection.delete(ids=ids[i : i + _DELETE_BATCH])
    return len(ids)


def query_chunks(
    query_embedding: list[float],
    owner: str,
    top_k: int = settings.top_k,
    document_id: str | None = None,
) -> list[dict]:
    """Return the top-k most similar chunks, optionally scoped to one doc."""
    collection = get_collection()
    n_results = min(top_k, max(collection.count(), 1))
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where=_visible_to(owner, document_id),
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


def _spread_evenly(items: list, max_chars: int) -> list:
    """Keep evenly spaced (text, metadata) pairs that fit the budget.

    Taking the first N chunks would summarise only the opening of a long
    document while looking like a summary of all of it.
    """
    total = sum(len(text) for text, _ in items)
    if total <= max_chars:
        return items
    keep = max(1, int(len(items) * max_chars / total))
    while keep > 1:
        step = (len(items) - 1) / (keep - 1)
        picked = [items[round(i * step)] for i in range(keep)]
        if sum(len(text) for text, _ in picked) <= max_chars:
            return picked
        keep -= 1
    return items[:1]


def get_document_chunks(document_id: str, owner: str, max_chars: int) -> list[dict]:
    """Return a document's chunks in reading order, within a character budget."""
    collection = get_collection()
    result = collection.get(
        where=_visible_to(owner, document_id),
        include=["documents", "metadatas"],
    )
    ordered = sorted(
        zip(result["documents"], result["metadatas"]),
        key=lambda pair: pair[1]["chunk_index"],
    )
    return [
        {
            "text": text,
            "score": None,  # no similarity ranking in reading order
            "chunk_index": metadata["chunk_index"],
            "document_id": metadata["document_id"],
            "filename": metadata.get("filename"),
            "page": metadata.get("page"),
        }
        for text, metadata in _spread_evenly(ordered, max_chars)
    ]
