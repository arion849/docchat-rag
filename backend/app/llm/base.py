"""LLM provider interface.

Every provider implements the same tiny surface so the rest of the app is
provider-agnostic. To add a new backend, implement this Protocol and register
it in factory.py.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal chat-completion contract."""

    model: str

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's text answer for the given prompts."""
        ...
