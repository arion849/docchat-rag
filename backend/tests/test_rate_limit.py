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
        vector_store, "query_chunks", lambda emb, owner, top_k=3, document_id=None: []
    )
    monkeypatch.setattr(rag, "get_llm", lambda: FakeLLM())

    first = client.post("/query", json={"question": "hi"})
    second = client.post("/query", json={"question": "hi"})

    assert first.status_code == 200
    assert second.status_code == 429
    assert "1 per 1 minute" in second.json()["detail"]


def test_limit_uses_proxy_header_not_forwarded_for(
    client, monkeypatch, enabled_limiter, real_store
):
    """Rotating X-Forwarded-For must not buy extra requests."""
    monkeypatch.setattr(settings, "client_ip_header", "x-real-ip")

    def list_as(real_ip, forwarded):
        headers = {"X-Real-IP": real_ip, "X-Forwarded-For": forwarded}
        return client.get("/documents", headers=headers).status_code

    assert list_as("1.1.1.1", "9.9.9.1") == 200
    assert list_as("1.1.1.1", "9.9.9.2") == 429
    assert list_as("2.2.2.2", "9.9.9.1") == 200


def test_rate_limit_defaults():
    """Defaults should stay demo-safe for a shared LLM key."""
    assert settings.rate_limit_query == "10/minute"
    assert settings.rate_limit_upload == "5/minute"
