"""Natural-language query endpoint.

Delegates to the RAG service: embed the question, retrieve top-k chunks,
build a grounded prompt, call the configured LLM, return answer + sources.
"""

from fastapi import APIRouter

from app.models.schemas import QueryRequest, QueryResponse
from app.services import rag

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
def ask_question(payload: QueryRequest) -> QueryResponse:
    """Answer a question against the ingested document(s)."""
    return rag.answer_question(payload)
