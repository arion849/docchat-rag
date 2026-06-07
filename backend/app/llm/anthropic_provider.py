"""Anthropic (Claude) provider. Swap in via LLM_PROVIDER=anthropic."""

from app.config import settings


class AnthropicProvider:
    """Wraps the Anthropic Messages API."""

    def __init__(self) -> None:
        self.model = settings.anthropic_model
        # TODO: import anthropic; self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Call Claude and return the response text.

        TODO:
            msg = self._client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return msg.content[0].text
        """
        raise NotImplementedError
