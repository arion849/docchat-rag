"""LLM provider interface.

Every provider implements the same tiny surface so the rest of the app is
provider-agnostic. To add a new backend, implement this Protocol and register
it in factory.py.
"""

from collections.abc import Iterator
from typing import Protocol, runtime_checkable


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
