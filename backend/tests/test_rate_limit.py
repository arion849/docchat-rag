"""Tests for per-IP rate limiting.

The limiter is disabled suite-wide in conftest.py; these tests re-enable it
on the shared limiter instance and reset its in-memory counters so they
don't bleed into other tests.
"""

import pytest

from app.config import settings
from app.rate_limit import limiter
from app.services import embeddings, rag, vector_store


@pytest.fixture
def enabled_limiter(monkeypatch):
    """Turn the limiter on with a 1/minute query limit, resetting counters."""
    monkeypatch.setattr(limiter, "enabled", True)
    monkeypatch.setattr(settings, "rate_limit_query", "1/minute")
    limiter.reset()
    yield limiter
    limiter.reset()


def test_query_rate_limited_when_enabled(client, monkeypatch, enabled_limiter):
    """With a 1/minute limit, the second query from one IP gets 429."""

    class FakeLLM:
        model = "fake-model"

        def complete(self, system_prompt: str, user_prompt: str) -> str:
            return "ok"

    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.0, 0.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(
        vector_store, "query_chunks", lambda emb, top_k=3, document_id=None: []
    )
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM())

    first = client.post("/query", json={"question": "hi"})
    second = client.post("/query", json={"question": "hi"})

    assert first.status_code == 200
    assert second.status_code == 429


def test_rate_limit_defaults():
    """Defaults should stay demo-safe relative to Groq's ~30 req/min free tier."""
    assert settings.rate_limit_query == "10/minute"
    assert settings.rate_limit_upload == "5/minute"
