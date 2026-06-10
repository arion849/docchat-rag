"""Tests for the query endpoints (plain and streaming)."""

import json

from app.services import embeddings, rag, vector_store


class FakeLLM:
    """Stand-in provider so tests never call an external API."""

    model = "fake-model"

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        assert "CONTEXT:" in user_prompt
        assert "QUESTION:" in user_prompt
        return "A mocked grounded answer."

    def complete_stream(self, system_prompt: str, user_prompt: str):
        for piece in ["A mocked ", "grounded ", "answer."]:
            yield piece


def parse_sse(body: str) -> list[tuple[str, dict]]:
    """Parse SSE text into (event, data) pairs."""
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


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


def test_query_stream_emits_sources_deltas_done(client, monkeypatch):
    """The SSE endpoint should send sources first, then deltas, then done."""
    fake_hits = [
        {
            "text": "DocChat is a RAG demo.",
            "score": 0.92,
            "chunk_index": 0,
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

    resp = client.post("/query/stream", json={"question": "What is DocChat?"})

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(resp.text)

    assert events[0][0] == "sources"
    assert events[0][1]["model"] == "fake-model"
    assert events[0][1]["sources"][0]["text"] == "DocChat is a RAG demo."
    deltas = [data["text"] for event, data in events if event == "delta"]
    assert "".join(deltas) == "A mocked grounded answer."
    assert events[-1][0] == "done"


def test_query_stream_reports_llm_failure_as_error_event(client, monkeypatch):
    """Mid-stream failures should surface as an SSE error event, not a 500."""

    class ExplodingLLM(FakeLLM):
        def complete_stream(self, system_prompt: str, user_prompt: str):
            raise RuntimeError("provider down")
            yield  # pragma: no cover - makes this a generator

    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store, "query_chunks", lambda emb, top_k=3, document_id=None: []
    )
    monkeypatch.setattr(rag, "get_llm", lambda: ExplodingLLM())

    resp = client.post("/query/stream", json={"question": "Anything?"})

    assert resp.status_code == 200
    events = parse_sse(resp.text)
    assert events[-1][0] == "error"
    assert "could not be generated" in events[-1][1]["detail"]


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
    assert "CONVERSATION SO FAR:" not in prompt
    assert prompt.index("CONTEXT:") < prompt.index("QUESTION:")


def test_build_prompt_includes_recent_history_only():
    """History should appear before CONTEXT, capped at the most recent turns."""
    from app.models.schemas import ChatTurn

    history = [
        ChatTurn(question=f"Q{i}", answer=f"A{i}")
        for i in range(rag.MAX_HISTORY_TURNS + 2)
    ]
    prompt = rag.build_prompt("What about cats?", [], history=history)
    assert "CONVERSATION SO FAR:" in prompt
    assert "User: Q0" not in prompt  # oldest turns dropped
    assert f"User: Q{len(history) - 1}" in prompt
    assert prompt.index("CONVERSATION SO FAR:") < prompt.index("CONTEXT:")


def test_build_prompt_truncates_long_history_answers():
    """Verbose past answers should be clipped so the prompt stays bounded."""
    from app.models.schemas import ChatTurn

    history = [ChatTurn(question="Q", answer="x" * 5000)]
    prompt = rag.build_prompt("Next?", [], history=history)
    assert "x" * rag.MAX_HISTORY_ANSWER_CHARS + " […]" in prompt
    assert "x" * (rag.MAX_HISTORY_ANSWER_CHARS + 1) not in prompt


def test_query_accepts_history(client, monkeypatch):
    """The endpoint should forward history into the prompt."""
    captured: dict = {}

    class CapturingLLM(FakeLLM):
        def complete(self, system_prompt: str, user_prompt: str) -> str:
            captured["prompt"] = user_prompt
            return super().complete(system_prompt, user_prompt)

    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store, "query_chunks", lambda emb, top_k=3, document_id=None: []
    )
    monkeypatch.setattr(rag, "get_llm", lambda: CapturingLLM())

    resp = client.post(
        "/query",
        json={
            "question": "What about pets?",
            "history": [{"question": "What is the rent?", "answer": "$1,200."}],
        },
    )

    assert resp.status_code == 200
    assert "User: What is the rent?" in captured["prompt"]
    assert "Assistant: $1,200." in captured["prompt"]
