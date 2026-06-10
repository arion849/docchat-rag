"""Anthropic (Claude) provider. Swap in via LLM_PROVIDER=anthropic."""

from collections.abc import Iterator

import anthropic

from app.config import settings


class AnthropicProvider:
    """Wraps the Anthropic Messages API."""

    def __init__(self) -> None:
        self.model = settings.anthropic_model
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Call Claude and return the response text."""
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return msg.content[0].text if msg.content else ""

    def complete_stream(self, system_prompt: str, user_prompt: str) -> Iterator[str]:
        """Call Claude and yield the response text as it is generated."""
        with self._client.messages.stream(
            model=self.model,
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        ) as stream:
            yield from stream.text_stream
