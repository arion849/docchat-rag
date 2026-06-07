"""LLM factory: resolve the configured provider at runtime.

This is the single switch point. `settings.llm_provider` decides which
implementation is returned; nothing else in the codebase needs to change.
"""

from functools import lru_cache

from app.config import settings
from app.llm.anthropic_provider import AnthropicProvider
from app.llm.base import LLMProvider
from app.llm.groq_provider import GroqProvider
from app.llm.openai_provider import OpenAIProvider

_PROVIDERS = {
    "groq": GroqProvider,
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
}


@lru_cache
def get_llm() -> LLMProvider:
    """Instantiate and cache the provider named by settings.llm_provider."""
    try:
        provider_cls = _PROVIDERS[settings.llm_provider]
    except KeyError as exc:  # pragma: no cover - guarded by config typing
        raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}") from exc
    return provider_cls()
