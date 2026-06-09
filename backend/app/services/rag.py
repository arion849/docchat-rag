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
    """Assemble a grounded user prompt from retrieved chunks."""
    if sources:
        context = "\n\n".join(
            f"[Source {i}]\n{source.text}"
            for i, source in enumerate(sources, start=1)
        )
    else:
        context = "(no relevant context found)"
    return f"CONTEXT:\n{context}\n\nQUESTION:\n{question}"


def answer_question(payload: QueryRequest) -> QueryResponse:
    """End-to-end RAG for a single question."""
    question_embedding = embeddings.embed_texts([payload.question])[0]
    hits = vector_store.query_chunks(
        question_embedding, document_id=payload.document_id
    )
    sources = [SourceChunk(**hit) for hit in hits]
    prompt = build_prompt(payload.question, sources)
    llm = get_llm()
    answer = llm.complete(SYSTEM_PROMPT, prompt)
    return QueryResponse(answer=answer, sources=sources, model=llm.model)
