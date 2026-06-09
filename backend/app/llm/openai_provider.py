"""OpenAI (GPT) provider. Swap in via LLM_PROVIDER=openai."""

from openai import OpenAI

from app.config import settings


class OpenAIProvider:
    """Wraps the OpenAI chat-completions API."""

    def __init__(self) -> None:
        self.model = settings.openai_model
        self._client = OpenAI(api_key=settings.openai_api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Call OpenAI and return the assistant message text."""
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""
