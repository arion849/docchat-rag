"""Groq provider (default). Free tier, OpenAI-compatible chat API."""

from collections.abc import Iterator

from groq import Groq

from app.config import settings


class GroqProvider:
    """Wraps the Groq chat-completions API."""

    def __init__(self) -> None:
        self.model = settings.groq_model
        self._client = Groq(api_key=settings.groq_api_key)

        self._options: dict = {"temperature": 0.2, "max_tokens": 2048}
        if "gpt-oss" in self.model:
            # Reasoning tokens count against the free quota; answering from
            # supplied context doesn't need much deliberation.
            self._options["extra_body"] = {"reasoning_effort": "low"}

    def _messages(self, system_prompt: str, user_prompt: str) -> list[dict]:
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Call Groq and return the assistant message text."""
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=self._messages(system_prompt, user_prompt),
            **self._options,
        )
        return resp.choices[0].message.content or ""

    def complete_stream(self, system_prompt: str, user_prompt: str) -> Iterator[str]:
        """Call Groq and yield the answer text as it is generated."""
        stream = self._client.chat.completions.create(
            model=self.model,
            messages=self._messages(system_prompt, user_prompt),
            **self._options,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta
