"""Retrieval-Augmented Generation orchestration.

Ties retrieval to generation: embed the question, fetch context, build a
grounded prompt, call the configured LLM, and return answer + sources.
"""

from collections.abc import Iterator

from app.llm.factory import get_llm
from app.models.schemas import ChatTurn, QueryRequest, QueryResponse, SourceChunk
from app.services import embeddings, vector_store

SYSTEM_PROMPT = (
    "You are DocChat, a careful assistant that answers strictly from the "
    "provided document context. If the answer is not in the context, say you "
    "don't know. Cite passages inline using their bracketed labels, e.g. "
    "[Source 2]. Do not invent facts. When a "
    "CONVERSATION SO FAR section is present, use it only to resolve what the "
    "question refers to — the answer itself must still come from CONTEXT."
)

# Bounds keep the prompt small on long chats: history is a courtesy for
# follow-ups ("what about cats?"), not a transcript replay.
MAX_HISTORY_TURNS = 4
MAX_HISTORY_ANSWER_CHARS = 600


def _format_history(history: list[ChatTurn]) -> str:
    """Render the most recent turns, with long answers truncated."""
    lines = []
    for turn in history[-MAX_HISTORY_TURNS:]:
        answer = turn.answer
        if len(answer) > MAX_HISTORY_ANSWER_CHARS:
            answer = answer[:MAX_HISTORY_ANSWER_CHARS].rstrip() + " […]"
        lines.append(f"User: {turn.question}\nAssistant: {answer}")
    return "\n\n".join(lines)


def build_prompt(
    question: str,
    sources: list[SourceChunk],
    history: list[ChatTurn] | None = None,
) -> str:
    """Assemble a grounded user prompt from retrieved chunks (+ chat history)."""
    if sources:
        context = "\n\n".join(
            f"[Source {i}]\n{source.text}"
            for i, source in enumerate(sources, start=1)
        )
    else:
        context = "(no relevant context found)"
    parts = []
    if history:
        parts.append(f"CONVERSATION SO FAR:\n{_format_history(history)}")
    parts.append(f"CONTEXT:\n{context}")
    parts.append(f"QUESTION:\n{question}")
    return "\n\n".join(parts)


def _retrieve(payload: QueryRequest) -> list[SourceChunk]:
    """Embed the question and fetch the top-k matching chunks."""
    question_embedding = embeddings.embed_texts([payload.question])[0]
    hits = vector_store.query_chunks(
        question_embedding, document_id=payload.document_id
    )
    return [SourceChunk(**hit) for hit in hits]


def answer_question(payload: QueryRequest) -> QueryResponse:
    """End-to-end RAG for a single question."""
    sources = _retrieve(payload)
    prompt = build_prompt(payload.question, sources, payload.history)
    llm = get_llm()
    answer = llm.complete(SYSTEM_PROMPT, prompt)
    return QueryResponse(answer=answer, sources=sources, model=llm.model)


def stream_answer(payload: QueryRequest) -> Iterator[tuple[str, dict]]:
    """End-to-end RAG, yielding (event, data) pairs for SSE delivery.

    Event order: one "sources" (retrieved chunks + model, sent up front so
    the UI can render the verification panel immediately), then "delta"
    events carrying answer text, then a final "done".
    """
    sources = _retrieve(payload)
    llm = get_llm()
    yield (
        "sources",
        {
            "sources": [source.model_dump() for source in sources],
            "model": llm.model,
        },
    )
    prompt = build_prompt(payload.question, sources, payload.history)
    for text in llm.complete_stream(SYSTEM_PROMPT, prompt):
        yield ("delta", {"text": text})
    yield ("done", {})
