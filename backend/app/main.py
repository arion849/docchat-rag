"""FastAPI application entry point.

Wires together configuration, CORS, and routers. Run locally with:

    uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.rate_limit import limiter
from app.routers import documents, query


def create_app() -> FastAPI:
    """Application factory. Keeps wiring testable and import-safe."""
    app = FastAPI(
        title="DocChat API",
        version="0.1.0",
        description="Upload a document and ask it questions (RAG).",
    )

    # Per-IP rate limiting; /health stays undecorated so probes are unlimited.
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # CORS: exact origins from config, plus an optional regex so Vercel
    # per-deployment preview URLs work without enumerating them.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(documents.router)
    app.include_router(query.router)

    @app.get("/health", tags=["meta"])
    def health() -> dict:
        """Liveness probe used by tests and deploy targets."""
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
