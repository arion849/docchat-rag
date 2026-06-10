"""OpenAI (GPT) provider. Swap in via LLM_PROVIDER=openai."""

from collections.abc import Iterator

from openai import OpenAI

from app.config import settings


class OpenAIProvider:
    """Wraps the OpenAI chat-completions API."""

    def __init__(self) -> None:
        self.model = settings.openai_model
        self._client = OpenAI(api_key=settings.openai_api_key)

    def _messages(self, system_prompt: str, user_prompt: str) -> list[dict]:
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Call OpenAI and return the assistant message text."""
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=self._messages(system_prompt, user_prompt),
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""

    def complete_stream(self, system_prompt: str, user_prompt: str) -> Iterator[str]:
        """Call OpenAI and yield the answer text as it is generated."""
        stream = self._client.chat.completions.create(
            model=self.model,
            messages=self._messages(system_prompt, user_prompt),
            temperature=0.2,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta
