"""Natural-language query endpoints.

Delegates to the RAG service: embed the question, retrieve top-k chunks,
build a grounded prompt, call the configured LLM, return answer + sources.
`/query` returns the full answer in one response; `/query/stream` delivers
it incrementally over Server-Sent Events.
"""

import json
import logging
from collections.abc import Iterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.config import settings
from app.llm.base import is_quota_error
from app.models.schemas import QueryRequest, QueryResponse
from app.rate_limit import limiter
from app.services import rag
from app.session import Owner

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])

NOT_FOUND = "This document is no longer available. Please upload it again."
QUOTA_REACHED = (
    "The demo has reached its free AI limit for now. Please try again later."
)


@router.post("", response_model=QueryResponse)
@limiter.limit(lambda: settings.rate_limit_query)
def ask_question(
    request: Request, payload: QueryRequest, owner: Owner
) -> QueryResponse:
    """Answer a question against the ingested document(s)."""
    try:
        return rag.answer_question(payload, owner)
    except rag.DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=NOT_FOUND) from exc
    except Exception as exc:
        if is_quota_error(exc):
            raise HTTPException(status_code=503, detail=QUOTA_REACHED) from exc
        raise


def _sse(event: str, data: dict) -> str:
    """Format one Server-Sent Event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/stream")
@limiter.limit(lambda: settings.rate_limit_query)
def ask_question_stream(
    request: Request, payload: QueryRequest, owner: Owner
) -> StreamingResponse:
    """Answer a question, streaming the answer token-by-token over SSE.

    Events: "sources" (retrieved chunks + model, first), then "delta"
    ({"text": ...}) as the answer generates, then "done". Failures after the
    stream has started can't become an HTTP error, so they arrive as an
    "error" event instead.
    """

    def event_stream() -> Iterator[str]:
        try:
            for event, data in rag.stream_answer(payload, owner):
                yield _sse(event, data)
        except rag.DocumentNotFoundError:
            yield _sse("error", {"detail": NOT_FOUND})
        except Exception as exc:
            logger.exception("Streaming query failed")
            detail = (
                QUOTA_REACHED
                if is_quota_error(exc)
                else "The answer could not be generated."
            )
            yield _sse("error", {"detail": detail})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        # SSE must not be buffered by intermediaries (nginx honors this hint).
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
