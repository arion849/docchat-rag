"""Shared pytest fixtures.

Provides a FastAPI TestClient and small sample files so tests don't depend on
external services. Embedding/LLM calls should be monkeypatched in tests to
keep the suite fast and offline.
"""

import os

# Must be set before app.config builds Settings: keeps the rate limiter
# inert for the whole suite (test_rate_limit.py re-enables it explicitly).
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import embeddings, vector_store


@pytest.fixture
def client() -> TestClient:
    """A TestClient with a valid visitor session."""
    return TestClient(app, headers={"X-Session-Id": "a" * 32})


@pytest.fixture
def real_store(tmp_path, monkeypatch):
    """A real, empty Chroma store with fake embeddings (no model download)."""
    monkeypatch.setattr(settings, "chroma_persist_dir", str(tmp_path / "chroma"))
    monkeypatch.setattr(
        embeddings, "embed_texts", lambda texts: [[0.1, 0.2, 0.3] for _ in texts]
    )
    vector_store._open_collection.cache_clear()
    yield vector_store
    vector_store._open_collection.cache_clear()


@pytest.fixture
def sample_txt_bytes() -> bytes:
    """Tiny in-memory TXT payload for upload tests."""
    return b"DocChat is a retrieval-augmented generation demo project."
