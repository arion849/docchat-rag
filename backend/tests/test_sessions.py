"""Visitors must never reach each other's documents.

These run against a real (temporary) Chroma store, because the guarantee
lives in the metadata filters that a mock would skip.
"""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.config import settings
from app.services import rag, sample_doc

ALICE = {"X-Session-Id": "alice-" + "a" * 30}
BOB = {"X-Session-Id": "bob-" + "b" * 30}


class FakeLLM:
    model = "fake-model"

    def complete(self, system_prompt, user_prompt):
        return "ok"


@pytest.fixture(autouse=True)
def _store(real_store, monkeypatch):
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM())


def upload(client, session, text):
    files = {"file": ("private.txt", text.encode(), "text/plain")}
    resp = client.post("/documents/upload", files=files, headers=session)
    assert resp.status_code == 200
    return resp.json()["document_id"]


def listed(client, session):
    docs = client.get("/documents", headers=session).json()
    return {doc["document_id"] for doc in docs}


@pytest.mark.parametrize("session_id", ["", "short", "x" * 65, "a b" * 12])
def test_session_header_is_required_and_validated(client, session_id):
    headers = {"X-Session-Id": session_id}
    assert client.get("/documents", headers=headers).status_code == 400
    assert client.post(
        "/query", json={"question": "Hi?"}, headers=headers
    ).status_code == 400


def test_documents_are_private_to_their_session(client):
    doc = upload(client, ALICE, "Alice earns $90,000.")

    assert listed(client, ALICE) == {doc}
    assert listed(client, BOB) == set()

    for mode in ("qa", "summary"):
        ask = {"question": "Salary?", "document_id": doc, "mode": mode}
        assert client.post("/query", json=ask, headers=BOB).status_code == 404
        assert client.post("/query", json=ask, headers=ALICE).status_code == 200

    # Searching everything must not leak across sessions either.
    everything = {"question": "Salary?"}
    assert client.post("/query", json=everything, headers=BOB).json()["sources"] == []
    assert client.post("/query", json=everything, headers=ALICE).json()["sources"]

    assert client.delete(f"/documents/{doc}", headers=BOB).status_code == 404
    assert listed(client, ALICE) == {doc}
    assert client.delete(f"/documents/{doc}", headers=ALICE).status_code == 200
    assert listed(client, ALICE) == set()


def test_sample_is_shared_but_cannot_be_deleted(client):
    client.post("/documents/sample", headers=ALICE)

    [doc] = client.get("/documents", headers=BOB).json()
    assert doc["is_sample"] is True
    assert client.delete("/documents/sample", headers=BOB).status_code == 404
    assert listed(client, BOB) == {sample_doc.SAMPLE_DOCUMENT_ID}


def test_uploads_expire_but_the_sample_stays(client, monkeypatch, real_store):
    upload(client, ALICE, "Temporary.")
    client.post("/documents/sample", headers=ALICE)

    later = time.time() + settings.document_ttl_hours * 3600 + 1
    monkeypatch.setattr(real_store.time, "time", lambda: later)

    # Hidden as soon as it expires, even before the sweep runs.
    assert listed(client, ALICE) == {"sample"}
    assert real_store.purge_expired() == 1
    assert real_store.purge_expired() == 0
    assert listed(client, ALICE) == {"sample"}


def test_raw_session_id_is_not_stored(client, real_store):
    upload(client, ALICE, "Hello there.")
    [metadata] = real_store.get_collection().get()["metadatas"]
    assert ALICE["X-Session-Id"] not in str(metadata)


def test_concurrent_first_requests_share_one_store(real_store):
    """Cold start: parallel first calls used to crash Chroma."""
    with ThreadPoolExecutor(8) as pool:
        stores = list(pool.map(lambda _: real_store.get_collection(), range(8)))
    assert all(store is stores[0] for store in stores)


def test_long_documents_are_sampled_to_the_end(client, real_store):
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 120 for i in range(60))
    doc = upload(client, ALICE, text)
    from app.session import owner_from_session

    owner = owner_from_session(ALICE["X-Session-Id"])
    everything = real_store.get_document_chunks(doc, owner, 10**9)
    sampled = real_store.get_document_chunks(doc, owner, 8000)

    assert sum(len(chunk["text"]) for chunk in sampled) <= 8000
    indices = [chunk["chunk_index"] for chunk in sampled]
    assert indices == sorted(indices)
    assert indices[0] == 0
    assert indices[-1] == everything[-1]["chunk_index"]
