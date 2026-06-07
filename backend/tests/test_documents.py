"""Tests for the document upload endpoint."""


def test_health_ok(client):
    """Sanity check that the app boots and the health route works."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_upload_txt_returns_document_id(client, sample_txt_bytes):
    """Uploading a TXT file should return a document_id and chunk count.

    TODO (once implemented):
        files = {"file": ("sample.txt", sample_txt_bytes, "text/plain")}
        resp = client.post("/documents/upload", files=files)
        assert resp.status_code == 200
        body = resp.json()
        assert body["num_chunks"] >= 1
        assert body["document_id"]
    """
    pass


def test_upload_rejects_unsupported_type(client):
    """Non-PDF/TXT uploads should be rejected with 400.

    TODO (once implemented): assert resp.status_code == 400
    """
    pass
