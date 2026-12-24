"""Tests for the built-in sample document endpoint."""

from app.services import chunking, embeddings, sample_doc, vector_store


def test_sample_returns_stable_id(client, monkeypatch):
    """First ingestion chunks + embeds the asset and returns the stable ID."""
    recorded: dict = {}

    def fake_add_chunks(document_id, chunks, vectors, filename, owner):
        recorded["owner"] = owner
        recorded["document_id"] = document_id
        recorded["num_chunks"] = len(chunks)
        recorded["filename"] = filename

    monkeypatch.setattr(vector_store, "first_chunk_metadata", lambda doc_id: None)
    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(vector_store, "add_chunks", fake_add_chunks)

    resp = client.post("/documents/sample")

    assert resp.status_code == 200
    body = resp.json()
    assert body["document_id"] == "sample"
    assert body["filename"] == "sample-lease.txt"
    assert body["num_chunks"] >= 1
    assert recorded["document_id"] == "sample"
    assert recorded["owner"] == vector_store.PUBLIC_OWNER
    assert recorded["num_chunks"] == body["num_chunks"]


def test_sample_is_idempotent(client, monkeypatch):
    """If the sample is already stored as public, nothing is re-embedded."""
    monkeypatch.setattr(
        vector_store,
        "first_chunk_metadata",
        lambda doc_id: {"document_id": "sample", "chunk_index": 0, "owner": "public"},
    )
    monkeypatch.setattr(vector_store, "document_chunk_count", lambda doc_id: 12)

    def fail_embed(texts):
        raise AssertionError("sample must not be re-embedded when already stored")

    monkeypatch.setattr(embeddings, "embed_texts", fail_embed)

    resp = client.post("/documents/sample")

    assert resp.status_code == 200
    assert resp.json() == {
        "document_id": "sample",
        "filename": "sample-lease.txt",
        "num_chunks": 12,
    }


def test_sample_reingests_legacy_data(client, monkeypatch):
    """A sample stored without an owner is deleted and re-ingested."""
    calls: dict = {}

    monkeypatch.setattr(
        vector_store,
        "first_chunk_metadata",
        lambda doc_id: {"document_id": "sample", "chunk_index": 0},
    )
    monkeypatch.setattr(
        vector_store,
        "delete_all_chunks",
        lambda doc_id: calls.setdefault("deleted", doc_id),
    )
    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store,
        "add_chunks",
        lambda doc_id, chunks, vectors, filename, owner: calls.setdefault(
            "added", len(chunks)
        ),
    )

    resp = client.post("/documents/sample")

    assert resp.status_code == 200
    assert calls["deleted"] == "sample"
    assert calls["added"] == resp.json()["num_chunks"]


def test_sample_asset_exists_and_chunks():
    """The bundled asset must exist and produce a useful number of chunks."""
    text = sample_doc._SAMPLE_PATH.read_text(encoding="utf-8")
    chunks = chunking.chunk_text(text)
    assert len(chunks) > 3
