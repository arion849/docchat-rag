"""Centralized configuration via environment variables.

All tunables live here so nothing is hardcoded elsewhere. Values are read
from the environment (and a local .env file) using pydantic-settings.

Swapping the LLM is a ONE-LINE change: set LLM_PROVIDER in your .env.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- LLM selection (the single switch) ---------------------------------
    # "groq" (default) | "anthropic" | "openai"
    llm_provider: Literal["groq", "anthropic", "openai"] = "groq"

    # Per-provider model names. Defaults chosen to be free / low cost.
    groq_model: str = "llama-3.3-70b-versatile"
    anthropic_model: str = "claude-sonnet-4-5"
    openai_model: str = "gpt-4o"

    # API keys (only the active provider's key is required at runtime).
    groq_api_key: str | None = None
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None

    # --- Embeddings (local, free) ------------------------------------------
    # ChromaDB's built-in ONNX function; model name is informational since
    # ONNXMiniLM_L6_V2 is fixed to this model.
    embedding_model: str = "all-MiniLM-L6-v2"

    # --- Vector store ------------------------------------------------------
    chroma_persist_dir: str = "./data/chroma"
    chroma_collection: str = "docchat"

    # --- Chunking ----------------------------------------------------------
    chunk_size: int = 800        # characters per chunk
    chunk_overlap: int = 120     # characters of overlap between chunks
    top_k: int = 3               # source chunks returned per query
    # Character budget for summary mode (document read in order, ~6k tokens).
    summary_context_chars: int = 24000

    # --- Server / CORS -----------------------------------------------------
    cors_origins: list[str] = ["http://localhost:3000"]
    # Optional regex for origins that can't be enumerated, e.g. Vercel
    # per-deployment preview URLs: ^https://myapp-[a-z0-9]+-team\.vercel\.app$
    cors_origin_regex: str | None = None
    max_upload_mb: int = 10

    # --- Rate limiting (per client IP, slowapi format) -----------------------
    rate_limit_enabled: bool = True
    rate_limit_query: str = "10/minute"   # Groq free tier is ~30 req/min org-wide
    rate_limit_upload: str = "5/minute"   # uploads are CPU-bound (embedding)

    @property
    def active_model(self) -> str:
        """Return the model name for the currently selected provider."""
        return {
            "groq": self.groq_model,
            "anthropic": self.anthropic_model,
            "openai": self.openai_model,
        }[self.llm_provider]


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor (import-safe, test-overridable)."""
    return Settings()


settings = get_settings()
