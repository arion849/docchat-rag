"""Groq provider (default). Free tier, OpenAI-compatible chat API."""

from groq import Groq

from app.config import settings


class GroqProvider:
    """Wraps the Groq chat-completions API."""

    def __init__(self) -> None:
        self.model = settings.groq_model
        self._client = Groq(api_key=settings.groq_api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Call Groq and return the assistant message text."""
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""
