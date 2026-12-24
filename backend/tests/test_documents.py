"""Tests for the document upload endpoint."""

import pytest

from app.config import settings
from app.services import chunking, embeddings, vector_store


def test_health_ok(client):
    """Sanity check that the app boots and the health route works."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_upload_txt_returns_document_id(client, sample_txt_bytes, monkeypatch):
    """Uploading a TXT file should return a document_id and chunk count."""
    stored: dict = {}

    def fake_add_chunks(document_id, chunks, vectors, filename, owner):
        stored["document_id"] = document_id
        stored["chunks"] = chunks
        stored["vectors"] = vectors
        stored["filename"] = filename

    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.1, 0.2, 0.3] for _ in texts]
    )
    monkeypatch.setattr(vector_store, "add_chunks", fake_add_chunks)

    files = {"file": ("sample.txt", sample_txt_bytes, "text/plain")}
    resp = client.post("/documents/upload", files=files)

    assert resp.status_code == 200
    body = resp.json()
    assert body["num_chunks"] >= 1
    assert body["document_id"] == stored["document_id"]
    assert body["filename"] == "sample.txt"
    assert stored["filename"] == "sample.txt"
    assert len(stored["chunks"]) == body["num_chunks"]
    assert len(stored["vectors"]) == body["num_chunks"]
    # TXT chunks carry their offset but no page number.
    assert stored["chunks"][0].start == 0
    assert stored["chunks"][0].page is None


def test_upload_rejects_unsupported_type(client):
    """Non-PDF/TXT uploads should be rejected with 400."""
    files = {"file": ("data.json", b"{}", "application/json")}
    resp = client.post("/documents/upload", files=files)
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]


def test_upload_rejects_empty_file(client, monkeypatch):
    """A file with no extractable text should be rejected with 400."""
    files = {"file": ("empty.txt", b"   \n  ", "text/plain")}
    resp = client.post("/documents/upload", files=files)
    assert resp.status_code == 400
    assert "No extractable text" in resp.json()["detail"]


def test_list_documents(client, monkeypatch):
    """GET /documents should return the stored documents."""
    monkeypatch.setattr(
        vector_store,
        "list_documents",
        lambda owner: [
            {"document_id": "abc", "filename": "lease.pdf", "num_chunks": 12},
            {"document_id": "sample", "filename": "sample-lease.txt", "num_chunks": 8},
        ],
    )

    resp = client.get("/documents")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    assert body[0] == {
        "document_id": "abc",
        "filename": "lease.pdf",
        "num_chunks": 12,
        "is_sample": False,
    }


def test_delete_document(client, monkeypatch):
    """DELETE /documents/{id} should remove the document's chunks."""
    deleted: list[str] = []

    def fake_delete(document_id, owner):
        deleted.append(document_id)
        return 12

    monkeypatch.setattr(vector_store, "delete_document", fake_delete)

    resp = client.delete("/documents/abc")

    assert resp.status_code == 200
    assert resp.json() == {"document_id": "abc", "num_chunks_deleted": 12}
    assert deleted == ["abc"]


def test_delete_missing_document_returns_404(client, monkeypatch):
    """Deleting an unknown document should 404."""
    monkeypatch.setattr(vector_store, "delete_document", lambda document_id, owner: 0)

    resp = client.delete("/documents/nope")

    assert resp.status_code == 404


@pytest.mark.parametrize(
    ("name", "content", "content_type"),
    [
        ("bad.pdf", b"%PDF-1.4 garbage", "application/pdf"),
        ("bad.docx", b"not a zip", chunking.DOCX_CONTENT_TYPE),
    ],
)
def test_upload_corrupt_file_returns_400(client, name, content, content_type):
    resp = client.post("/documents/upload", files={"file": (name, content, content_type)})
    assert resp.status_code == 400
    assert "couldn't be read" in resp.json()["detail"]


def test_upload_rejects_too_many_chunks(client, monkeypatch):
    """The cap applies before any embedding work is done."""

    def fail_embed(texts):
        raise AssertionError("must not embed an oversized document")

    monkeypatch.setattr(settings, "max_chunks_per_document", 1)
    monkeypatch.setattr(embeddings, "embed_texts", fail_embed)

    files = {"file": ("long.txt", b"A sentence here. " * 200, "text/plain")}
    assert client.post("/documents/upload", files=files).status_code == 413
