"""FastAPI application entry point.

Wires together configuration, CORS, and routers. Run locally with:

    uvicorn app.main:app --reload --port 8000
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.rate_limit import limiter, rate_limit_handler
from app.routers import documents, query
from app.services import vector_store

logger = logging.getLogger(__name__)

PURGE_INTERVAL_SECONDS = 3600


async def _purge_expired_forever() -> None:
    """Delete expired uploads at startup and then hourly."""
    while True:
        try:
            deleted = await run_in_threadpool(vector_store.purge_expired)
            if deleted:
                logger.info("Purged %d expired chunks", deleted)
        except Exception:
            logger.exception("Purging expired documents failed")
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    task = asyncio.create_task(_purge_expired_forever())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


def create_app() -> FastAPI:
    """Application factory. Keeps wiring testable and import-safe."""
    app = FastAPI(
        title="DocChat API",
        version="0.1.0",
        description="Upload a document and ask it questions (RAG).",
        lifespan=lifespan,
    )

    # Per-IP rate limiting; /health stays undecorated so probes are unlimited.
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)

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
