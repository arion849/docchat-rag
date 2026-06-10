"""Natural-language query endpoints.

Delegates to the RAG service: embed the question, retrieve top-k chunks,
build a grounded prompt, call the configured LLM, return answer + sources.
`/query` returns the full answer in one response; `/query/stream` delivers
it incrementally over Server-Sent Events.
"""

import json
import logging
from collections.abc import Iterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.config import settings
from app.models.schemas import QueryRequest, QueryResponse
from app.rate_limit import limiter
from app.services import rag

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
@limiter.limit(lambda: settings.rate_limit_query)
def ask_question(request: Request, payload: QueryRequest) -> QueryResponse:
    """Answer a question against the ingested document(s)."""
    return rag.answer_question(payload)


def _sse(event: str, data: dict) -> str:
    """Format one Server-Sent Event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/stream")
@limiter.limit(lambda: settings.rate_limit_query)
def ask_question_stream(request: Request, payload: QueryRequest) -> StreamingResponse:
    """Answer a question, streaming the answer token-by-token over SSE.

    Events: "sources" (retrieved chunks + model, first), then "delta"
    ({"text": ...}) as the answer generates, then "done". Failures after the
    stream has started can't become an HTTP error, so they arrive as an
    "error" event instead.
    """

    def event_stream() -> Iterator[str]:
        try:
            for event, data in rag.stream_answer(payload):
                yield _sse(event, data)
        except Exception:
            logger.exception("Streaming query failed")
            yield _sse("error", {"detail": "The answer could not be generated."})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        # SSE must not be buffered by intermediaries (nginx honors this hint).
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
