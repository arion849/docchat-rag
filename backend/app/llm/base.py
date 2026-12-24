"""LLM provider interface.

Every provider implements the same tiny surface so the rest of the app is
provider-agnostic. To add a new backend, implement this Protocol and register
it in factory.py.
"""

from collections.abc import Iterator
from typing import Protocol, runtime_checkable


def is_quota_error(exc: Exception) -> bool:
    """True when a provider rejected the call for rate or quota limits.

    The Groq, Anthropic, and OpenAI SDKs all expose `status_code`, so callers
    don't need to import any of them.
    """
    return getattr(exc, "status_code", None) == 429


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal chat-completion contract."""

    model: str

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's text answer for the given prompts."""
        ...

    def complete_stream(self, system_prompt: str, user_prompt: str) -> Iterator[str]:
        """Yield the model's text answer incrementally as it is generated."""
        ...
