"""Pydantic request/response models shared across routers.

These define the API contract the frontend depends on. Keeping them in one
place makes the contract easy to read and to generate types from later.
"""

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    """Returned after a document is ingested."""

    document_id: str = Field(..., description="ID used to scope later queries.")
    filename: str
    num_chunks: int = Field(..., description="Chunks created and embedded.")


class DocumentInfo(BaseModel):
    """A stored document, as listed by GET /documents."""

    document_id: str
    filename: str
    num_chunks: int


class DeleteResponse(BaseModel):
    """Returned after a document is deleted."""

    document_id: str
    num_chunks_deleted: int


class ChatTurn(BaseModel):
    """One prior question/answer pair, used for follow-up questions."""

    question: str
    answer: str


class QueryRequest(BaseModel):
    """Incoming question from the user."""

    question: str = Field(..., min_length=1)
    document_id: str | None = Field(
        default=None,
        description="Restrict retrieval to one document. None = search all.",
    )
    history: list[ChatTurn] = Field(
        default_factory=list,
        description="Prior turns, oldest first, so follow-ups have context. "
        "Only the most recent turns are included in the prompt.",
    )


class SourceChunk(BaseModel):
    """A retrieved chunk surfaced so the user can verify the answer."""

    text: str
    score: float = Field(..., description="Similarity score (higher = closer).")
    chunk_index: int
    document_id: str


class QueryResponse(BaseModel):
    """Answer plus the top-k chunks used to generate it."""

    answer: str
    sources: list[SourceChunk]
    model: str = Field(..., description="LLM model that produced the answer.")
