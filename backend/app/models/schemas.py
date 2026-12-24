"""Pydantic request/response models shared across routers.

These define the API contract the frontend depends on. Keeping them in one
place makes the contract easy to read and to generate types from later.
"""

from typing import Literal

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
    is_sample: bool = Field(
        default=False, description="The shared built-in sample; can't be deleted."
    )


class DeleteResponse(BaseModel):
    """Returned after a document is deleted."""

    document_id: str
    num_chunks_deleted: int


class ChatTurn(BaseModel):
    """One prior question/answer pair, used for follow-up questions."""

    question: str = Field(..., max_length=2000)
    answer: str = Field(..., max_length=20000)


class QueryRequest(BaseModel):
    """Incoming question from the user."""

    question: str = Field(..., min_length=1, max_length=2000)
    document_id: str | None = Field(
        default=None,
        description="Restrict retrieval to one document. None = search all.",
    )
    history: list[ChatTurn] = Field(
        default_factory=list,
        max_length=20,
        description="Prior turns, oldest first, so follow-ups have context. "
        "Only the most recent turns are included in the prompt.",
    )
    mode: Literal["auto", "qa", "summary"] = Field(
        default="auto",
        description=(
            "auto = detect summary-style questions; summary = read the "
            "document in order instead of similarity search."
        ),
    )


class SourceChunk(BaseModel):
    """A retrieved chunk surfaced so the user can verify the answer."""

    text: str
    score: float | None = Field(
        default=None,
        description="Similarity score (higher = closer); null in summary mode.",
    )
    chunk_index: int
    document_id: str
    filename: str | None = Field(
        default=None,
        description="Source document's filename, so cross-document answers "
        "can say where each passage came from.",
    )
    page: int | None = Field(
        default=None, description="1-based page number (PDF documents only)."
    )


class QueryResponse(BaseModel):
    """Answer plus the retrieved chunks and which of them it cited."""

    answer: str
    sources: list[SourceChunk]
    cited: list[int] = Field(
        default_factory=list,
        description="Indices into `sources` the answer actually cited, in "
        "first-appearance order. Empty = no usable inline citations.",
    )
    highlights: list[list[tuple[int, int]]] = Field(
        default_factory=list,
        description="Parallel to `sources`: (start, end) character spans of "
        "the sentences in each passage that back the answer.",
    )
    model: str = Field(..., description="LLM model that produced the answer.")
    mode: Literal["qa", "summary"] = Field(
        default="qa", description="How the context was retrieved."
    )
