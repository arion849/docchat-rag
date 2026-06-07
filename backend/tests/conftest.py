"""Shared pytest fixtures.

Provides a FastAPI TestClient and small sample files so tests don't depend on
external services. Embedding/LLM calls should be monkeypatched in tests to
keep the suite fast and offline.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """A TestClient bound to the application instance."""
    return TestClient(app)


@pytest.fixture
def sample_txt_bytes() -> bytes:
    """Tiny in-memory TXT payload for upload tests."""
    return b"DocChat is a retrieval-augmented generation demo project."
