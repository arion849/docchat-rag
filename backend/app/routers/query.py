"""Natural-language query endpoint.

Delegates to the RAG service: embed the question, retrieve top-k chunks,
build a grounded prompt, call the configured LLM, return answer + sources.
"""

from fastapi import APIRouter, Request

from app.config import settings
from app.models.schemas import QueryRequest, QueryResponse
from app.rate_limit import limiter
from app.services import rag

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
@limiter.limit(lambda: settings.rate_limit_query)
def ask_question(request: Request, payload: QueryRequest) -> QueryResponse:
    """Answer a question against the ingested document(s)."""
    return rag.answer_question(payload)
