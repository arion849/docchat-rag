"""Retrieval-Augmented Generation orchestration.

Ties retrieval to generation: embed the question, fetch context, build a
grounded prompt, call the configured LLM, and return answer + sources.
"""

from app.llm.factory import get_llm
from app.models.schemas import QueryRequest, QueryResponse, SourceChunk
from app.services import embeddings, vector_store

SYSTEM_PROMPT = (
    "You are DocChat, a careful assistant that answers strictly from the "
    "provided document context. If the answer is not in the context, say you "
    "don't know. Cite the relevant passages. Do not invent facts."
)


def build_prompt(question: str, sources: list[SourceChunk]) -> str:
    """Assemble a grounded user prompt from retrieved chunks.

    TODO:
        - Number each source chunk for easy citation.
        - Clearly separate CONTEXT from the QUESTION.
    """
    raise NotImplementedError


def answer_question(payload: QueryRequest) -> QueryResponse:
    """End-to-end RAG for a single question.

    TODO:
        1. q_emb = embeddings.embed_texts([payload.question])[0]
        2. hits = vector_store.query_chunks(q_emb, document_id=payload.document_id)
        3. prompt = build_prompt(payload.question, hits)
        4. llm = get_llm(); answer = llm.complete(SYSTEM_PROMPT, prompt)
        5. return QueryResponse(answer=..., sources=..., model=llm.model)
    """
    raise NotImplementedError
