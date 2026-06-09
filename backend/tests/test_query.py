"""Tests for the query endpoint."""

from app.services import embeddings, rag, vector_store


class FakeLLM:
    """Stand-in provider so tests never call an external API."""

    model = "fake-model"

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        assert "CONTEXT:" in user_prompt
        assert "QUESTION:" in user_prompt
        return "A mocked grounded answer."


def test_query_returns_answer_and_sources(client, monkeypatch):
    """A query should return an answer plus up to top_k source chunks."""
    fake_hits = [
        {
            "text": "DocChat is a RAG demo.",
            "score": 0.92,
            "chunk_index": 0,
            "document_id": "doc1",
        },
        {
            "text": "It uses ChromaDB for retrieval.",
            "score": 0.85,
            "chunk_index": 1,
            "document_id": "doc1",
        },
    ]
    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store,
        "query_chunks",
        lambda emb, top_k=3, document_id=None: fake_hits,
    )
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM())

    resp = client.post(
        "/query", json={"question": "What is DocChat?", "document_id": "doc1"}
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["answer"] == "A mocked grounded answer."
    assert body["model"] == "fake-model"
    assert len(body["sources"]) <= 3
    assert body["sources"][0]["text"] == "DocChat is a RAG demo."
    assert body["sources"][0]["score"] == 0.92


def test_query_requires_non_empty_question(client):
    """An empty question should fail validation with 422."""
    resp = client.post("/query", json={"question": ""})
    assert resp.status_code == 422


def test_build_prompt_numbers_sources():
    """Prompt should number sources and separate CONTEXT from QUESTION."""
    from app.models.schemas import SourceChunk

    sources = [
        SourceChunk(text="First passage.", score=0.9, chunk_index=0, document_id="d"),
        SourceChunk(text="Second passage.", score=0.8, chunk_index=1, document_id="d"),
    ]
    prompt = rag.build_prompt("What?", sources)
    assert "[Source 1]\nFirst passage." in prompt
    assert "[Source 2]\nSecond passage." in prompt
    assert prompt.index("CONTEXT:") < prompt.index("QUESTION:")
