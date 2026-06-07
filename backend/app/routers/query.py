"""Natural-language query endpoint.

Flow (to implement):
    1. Embed the question.
    2. Retrieve top-k chunks from the vector store.
    3. Build a grounded prompt and call the configured LLM.
    4. Return the answer plus the source chunks.
"""

from fastapi import APIRouter, HTTPException

from app.models.schemas import QueryRequest, QueryResponse

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def ask_question(payload: QueryRequest) -> QueryResponse:
    """Answer a question against the ingested document(s).

    TODO:
        - Delegate to services.rag.answer_question(payload).
        - Surface the top-k SourceChunks in the response.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet.")
