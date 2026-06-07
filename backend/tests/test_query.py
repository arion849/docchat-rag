"""Tests for the query endpoint."""


def test_query_returns_answer_and_sources(client, monkeypatch):
    """A query should return an answer plus up to top_k source chunks.

    TODO (once implemented):
        - Monkeypatch the LLM provider's `complete` to return a fixed string.
        - Monkeypatch retrieval to return deterministic chunks.
        - Assert response has `answer`, `sources` (<= 3), and `model`.
    """
    pass


def test_query_requires_non_empty_question(client):
    """An empty question should fail validation with 422.

    TODO (once implemented):
        resp = client.post("/query", json={"question": ""})
        assert resp.status_code == 422
    """
    pass
