"""Tests for the query endpoints (plain and streaming)."""

import json

import pytest

from app.services import embeddings, rag, vector_store

FAKE_HITS = [
    {
        "text": "DocChat is a RAG demo.",
        "score": 0.92,
        "chunk_index": 0,
        "document_id": "doc1",
        "filename": "demo.txt",
        "page": None,
    },
    {
        "text": "It uses ChromaDB for retrieval.",
        "score": 0.85,
        "chunk_index": 1,
        "document_id": "doc1",
        "filename": "demo.txt",
        "page": 2,
    },
]


class FakeLLM:
    """Stand-in provider so tests never call an external API."""

    model = "fake-model"

    def __init__(self, reply: str = "A mocked grounded answer."):
        self.reply = reply

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        assert "CONTEXT:" in user_prompt
        assert "QUESTION:" in user_prompt
        return self.reply

    def complete_stream(self, system_prompt: str, user_prompt: str):
        midpoint = len(self.reply) // 2
        yield self.reply[:midpoint]
        yield self.reply[midpoint:]


def parse_sse(body: str) -> list[tuple[str, dict]]:
    """Parse SSE text into (event, data) pairs."""
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def _patch_qa(monkeypatch, reply: str = "A mocked grounded answer.") -> None:
    """Wire the QA retrieval path to fakes."""
    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store,
        "query_chunks",
        lambda emb, owner, top_k=3, document_id=None: FAKE_HITS,
    )
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM(reply))


def test_query_returns_answer_and_sources(client, monkeypatch):
    """A query should return an answer plus up to top_k source chunks."""
    _patch_qa(monkeypatch)

    resp = client.post(
        "/query", json={"question": "What is DocChat?", "document_id": "doc1"}
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["answer"] == "A mocked grounded answer."
    assert body["model"] == "fake-model"
    assert body["mode"] == "qa"
    assert body["cited"] == []  # no inline markers in the mocked answer
    assert len(body["sources"]) <= 3
    assert body["sources"][0]["text"] == "DocChat is a RAG demo."
    assert body["sources"][0]["score"] == 0.92


def test_query_reports_cited_sources(client, monkeypatch):
    """[Source N] markers in the answer become 0-based cited indices."""
    _patch_qa(monkeypatch, "DocChat uses ChromaDB for retrieval [Source 2].")

    resp = client.post(
        "/query", json={"question": "What store does it use?", "document_id": "doc1"}
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["cited"] == [1]
    assert body["sources"][1]["page"] == 2
    assert body["sources"][1]["filename"] == "demo.txt"
    # The answer reuses Source 2's wording, so that sentence is highlighted.
    assert body["highlights"][0] == []
    [[start, end]] = body["highlights"][1]
    assert FAKE_HITS[1]["text"][start:end] == "It uses ChromaDB for retrieval."


def test_summary_mode_reads_document_in_order(client, monkeypatch):
    """Summary questions skip similarity search and read chunks in order."""
    ordered = [
        {
            "text": f"Section {i}.",
            "score": None,
            "chunk_index": i,
            "document_id": "doc1",
            "page": None,
        }
        for i in range(3)
    ]
    requested: dict = {}

    def fake_get_document_chunks(document_id, owner, max_chars):
        requested["document_id"] = document_id
        return ordered

    def fail_embed(texts):
        raise AssertionError("summary mode must not embed the question")

    monkeypatch.setattr(embeddings, "embed_texts", fail_embed)
    monkeypatch.setattr(vector_store, "get_document_chunks", fake_get_document_chunks)
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM("A summary."))

    resp = client.post(
        "/query",
        json={"question": "Summarize this document", "document_id": "doc1"},
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "summary"
    assert requested["document_id"] == "doc1"
    assert [s["score"] for s in body["sources"]] == [None, None, None]


def test_explicit_summary_mode(client, monkeypatch):
    """mode=summary forces ordered reading even for non-summary wording."""
    monkeypatch.setattr(
        vector_store,
        "get_document_chunks",
        lambda document_id, owner, max_chars: FAKE_HITS,
    )
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM("I don't know."))

    resp = client.post(
        "/query",
        json={"question": "Give me the gist", "document_id": "doc1", "mode": "summary"},
    )

    assert resp.status_code == 200
    assert resp.json()["mode"] == "summary"


def test_summary_without_document_falls_back_to_qa(client, monkeypatch):
    """Without a document_id there is no reading order; use retrieval."""
    _patch_qa(monkeypatch)

    resp = client.post(
        "/query", json={"question": "Summarize everything", "mode": "summary"}
    )

    assert resp.status_code == 200
    assert resp.json()["mode"] == "qa"


def test_query_stream_emits_sources_deltas_done(client, monkeypatch):
    """The SSE endpoint should send sources first, then deltas, then done."""
    _patch_qa(monkeypatch, "Built on ChromaDB [Source 2].")

    resp = client.post("/query/stream", json={"question": "What is DocChat?"})

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(resp.text)

    assert events[0][0] == "sources"
    assert events[0][1]["model"] == "fake-model"
    assert events[0][1]["mode"] == "qa"
    assert events[0][1]["sources"][0]["text"] == "DocChat is a RAG demo."
    deltas = [data["text"] for event, data in events if event == "delta"]
    assert "".join(deltas) == "Built on ChromaDB [Source 2]."
    assert events[-1][0] == "done"
    assert events[-1][1]["cited"] == [1]
    # Highlight spans ride along on "done", parallel to the sources.
    assert len(events[-1][1]["highlights"]) == len(FAKE_HITS)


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
        vector_store, "query_chunks", lambda emb, owner, top_k=3, document_id=None: []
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


def test_summary_prompt_labels_both_ends_of_each_passage():
    """Stops section numbers in the text being cited as source numbers."""
    from app.models.schemas import SourceChunk

    source = SourceChunk(
        text="SECTION 12. Utilities.", score=None, chunk_index=0, document_id="d"
    )
    prompt = rag.build_prompt("Summarize", [source], mode="summary")
    assert "Only [Source 1] to [Source 1] exist" in prompt
    assert "Utilities.\n(end of passage, cite as [Source 1])" in prompt
    assert "end of passage" not in rag.build_prompt("What?", [source])


def test_build_prompt_names_documents_when_context_spans_several():
    """Cross-document context labels each source with its filename."""
    from app.models.schemas import SourceChunk

    sources = [
        SourceChunk(
            text="Rent is $1,450.",
            score=0.9,
            chunk_index=0,
            document_id="a",
            filename="lease.pdf",
        ),
        SourceChunk(
            text="Coverage starts May 1.",
            score=0.8,
            chunk_index=2,
            document_id="b",
            filename="policy.docx",
        ),
    ]
    prompt = rag.build_prompt("When does coverage start?", sources)
    assert "[Source 1] (from lease.pdf)" in prompt
    assert "[Source 2] (from policy.docx)" in prompt

    # Single-document context keeps the plain labels.
    sources[1].document_id = "a"
    sources[1].filename = "lease.pdf"
    prompt = rag.build_prompt("When?", sources)
    assert "(from lease.pdf)" not in prompt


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
        vector_store, "query_chunks", lambda emb, owner, top_k=3, document_id=None: []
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


def test_extract_citations_orders_by_first_appearance():
    answer = "Rent is $1000 [Source 3]. Late fees apply [Sources 1 and 3]."
    assert rag.extract_citations(answer, 3) == [2, 0]


def test_extract_citations_drops_invalid_numbers():
    assert rag.extract_citations("A claim [Source 7].", 2) == []


def test_extract_citations_without_markers():
    assert rag.extract_citations("Plain answer.", 3) == []


def test_query_unknown_document_returns_404(client, monkeypatch):
    """An expired or foreign document must not reach the LLM."""
    _patch_qa(monkeypatch)
    monkeypatch.setattr(
        vector_store, "query_chunks", lambda emb, owner, top_k=3, document_id=None: []
    )
    payload = {"question": "Hi?", "document_id": "gone"}

    resp = client.post("/query", json=payload)
    assert resp.status_code == 404

    events = parse_sse(client.post("/query/stream", json=payload).text)
    assert [event for event, _ in events] == ["error"]
    assert "no longer available" in events[0][1]["detail"]


def test_provider_quota_error_is_explained(client, monkeypatch):
    """A 429 from the LLM provider becomes a clear message, not a 500."""

    class QuotaError(Exception):
        status_code = 429

    class ExhaustedLLM(FakeLLM):
        def complete(self, system_prompt, user_prompt):
            raise QuotaError

        def complete_stream(self, system_prompt, user_prompt):
            raise QuotaError
            yield  # pragma: no cover - makes this a generator

    _patch_qa(monkeypatch)
    monkeypatch.setattr(rag, "get_llm", lambda: ExhaustedLLM())

    resp = client.post("/query", json={"question": "Hi?"})
    assert resp.status_code == 503
    assert "free AI limit" in resp.json()["detail"]

    events = parse_sse(client.post("/query/stream", json={"question": "Hi?"}).text)
    assert "free AI limit" in events[-1][1]["detail"]


def test_query_rejects_oversized_input(client):
    assert client.post("/query", json={"question": "x" * 2001}).status_code == 422


@pytest.mark.parametrize("path", ["/query", "/query/stream"])
def test_native_gpt_oss_citations_are_normalised(client, monkeypatch, path):
    """gpt-oss writes 【Source 1】; the UI and citation parser expect [Source 1]."""

    class GptOssLLM(FakeLLM):
        def complete(self, system_prompt: str, user_prompt: str) -> str:
            return "The fee is $75\u3010Source\u202f1\u3011."

        def complete_stream(self, system_prompt: str, user_prompt: str):
            yield from ("The fee is $75\u3010", "Source\u202f1", "\u3011.")

    hit = {
        "text": "A late fee of $75 applies.",
        "score": 0.9,
        "chunk_index": 0,
        "document_id": "d",
        "filename": "lease.txt",
        "page": None,
    }
    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store,
        "query_chunks",
        lambda emb, owner, top_k=3, document_id=None: [hit],
    )
    monkeypatch.setattr(rag, "get_llm", lambda: GptOssLLM())

    resp = client.post(path, json={"question": "What is the late fee?"})

    if path == "/query":
        answer, cited = resp.json()["answer"], resp.json()["cited"]
    else:
        events = parse_sse(resp.text)
        answer = "".join(data["text"] for name, data in events if name == "delta")
        cited = events[-1][1]["cited"]
    assert answer == "The fee is $75[Source\u202f1]."
    assert cited == [0]
