"""Retrieval-Augmented Generation orchestration.

Ties retrieval to generation: embed the question and fetch the top-k chunks
(or, for summaries, read the document in order), build a grounded prompt,
call the configured LLM, and report which sources the answer actually cited.
"""

import logging
import re
from collections.abc import Iterator
from typing import Literal

from app.config import settings
from app.llm.factory import get_llm
from app.models.schemas import ChatTurn, QueryRequest, QueryResponse, SourceChunk
from app.services import embeddings, vector_store
from app.services.highlighting import compute_highlights

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are DocChat, a careful assistant that answers strictly from the "
    "provided document context. If the answer is not in the context, say you "
    "don't know. Cite passages inline using their bracketed labels, e.g. "
    "[Source 2], and only cite sources you actually used. Always use exactly "
    "that citation format. Keep answers short: plain sentences or a simple "
    "bullet list, without headings or tables. Do not invent "
    "facts. When a CONVERSATION SO FAR section is present, use it only to "
    "resolve what the question refers to — the answer itself must still "
    "come from CONTEXT."
)


class DocumentNotFoundError(Exception):
    """The requested document doesn't exist for this visitor (or expired)."""


# Bounds keep the prompt small on long chats: history is a courtesy for
# follow-ups ("what about cats?"), not a transcript replay.
MAX_HISTORY_TURNS = 4
MAX_HISTORY_ANSWER_CHARS = 600

# Questions that ask about the document as a whole — similarity search on
# these embeds almost no meaning, so we read the document in order instead.
_SUMMARY_RE = re.compile(
    r"\b(summar\w*|overview|tl;?dr|key points|main points|"
    r"what (is|'s) th(is|e) (document|doc|file|text) about)\b",
    re.IGNORECASE,
)

# Matches "[Source 2]", "[Sources 1 and 3]", "[source 1, 2]", ...
_CITATION_RE = re.compile(r"\[\s*sources?\b([^\]]*)\]", re.IGNORECASE)

# gpt-oss often writes 【Source 2】, its native citation style, whatever the
# prompt says. One character maps to one, so this is safe on streamed pieces.
_BRACKETS = str.maketrans("【】", "[]")


def _format_history(history: list[ChatTurn]) -> str:
    """Render the most recent turns, with long answers truncated."""
    lines = []
    for turn in history[-MAX_HISTORY_TURNS:]:
        answer = turn.answer
        if len(answer) > MAX_HISTORY_ANSWER_CHARS:
            answer = answer[:MAX_HISTORY_ANSWER_CHARS].rstrip() + " […]"
        lines.append(f"User: {turn.question}\nAssistant: {answer}")
    return "\n\n".join(lines)


def _source_label(source: SourceChunk, multi_doc: bool) -> str:
    """Filename tag appended to a source header in cross-document prompts."""
    if multi_doc and source.filename:
        return f" (from {source.filename})"
    return ""


def build_prompt(
    question: str,
    sources: list[SourceChunk],
    history: list[ChatTurn] | None = None,
    mode: Literal["qa", "summary"] = "qa",
) -> str:
    """Assemble a grounded user prompt from retrieved chunks (+ chat history)."""
    if sources:
        # When retrieval spans documents, name each one so the answer can
        # say where a fact came from ("According to lease.pdf ...").
        multi_doc = len({source.document_id for source in sources}) > 1
        # A summary cites a dozen passages, and a document's own "SECTION 12"
        # headings get mistaken for source numbers. Repeating the label after
        # each passage prevents that.
        context = "\n\n".join(
            f"[Source {i}]{_source_label(source, multi_doc)}\n{source.text}"
            + (f"\n(end of passage, cite as [Source {i}])" if mode == "summary" else "")
            for i, source in enumerate(sources, start=1)
        )
    else:
        context = "(no relevant context found)"
    if mode == "summary":
        context = (
            "The context below is passages from the document in reading order. "
            "Long documents are sampled evenly from start to end. Only "
            f"[Source 1] to [Source {len(sources)}] exist; the document's own "
            "section numbers are not source numbers.\n\n"
        ) + context
    parts = []
    if history:
        parts.append(f"CONVERSATION SO FAR:\n{_format_history(history)}")
    parts.append(f"CONTEXT:\n{context}")
    parts.append(f"QUESTION:\n{question}")
    return "\n\n".join(parts)


def extract_citations(answer: str, num_sources: int) -> list[int]:
    """Return the source indices an answer cites via [Source N] markers.

    Indices are 0-based, deduplicated, in first-appearance order; numbers
    outside 1..num_sources are ignored. Handles compound markers like
    "[Sources 1 and 3]".
    """
    cited: list[int] = []
    for match in _CITATION_RE.finditer(answer):
        for raw in re.findall(r"\d+", match.group(1)):
            idx = int(raw) - 1
            if 0 <= idx < num_sources and idx not in cited:
                cited.append(idx)
    return cited


def _resolve_mode(payload: QueryRequest) -> Literal["qa", "summary"]:
    """Decide qa vs summary; summary needs a document to read in order."""
    wants_summary = payload.mode == "summary" or (
        payload.mode == "auto" and _SUMMARY_RE.search(payload.question) is not None
    )
    if wants_summary and payload.document_id is None:
        logger.info("Summary requested without document_id; using retrieval")
        return "qa"
    return "summary" if wants_summary else "qa"


def search(
    payload: QueryRequest, owner: str, top_k: int = settings.top_k
) -> list[dict]:
    """Rank stored chunks against a question.

    The evaluation suite (evals/) scores this function, so any change to how
    passages are found belongs here.
    """
    question_embedding = embeddings.embed_texts([payload.question])[0]
    return vector_store.query_chunks(
        question_embedding, owner, top_k=top_k, document_id=payload.document_id
    )


def _retrieve(
    payload: QueryRequest, owner: str, mode: Literal["qa", "summary"]
) -> list[SourceChunk]:
    """Fetch context: top-k similar chunks, or the document in reading order."""
    if mode == "summary":
        hits = vector_store.get_document_chunks(
            payload.document_id, owner, settings.summary_context_chars
        )
    else:
        hits = search(payload, owner)
    if payload.document_id is not None and not hits:
        raise DocumentNotFoundError(payload.document_id)
    return [SourceChunk(**hit) for hit in hits]


def answer_question(payload: QueryRequest, owner: str) -> QueryResponse:
    """End-to-end RAG for a single question."""
    mode = _resolve_mode(payload)
    sources = _retrieve(payload, owner, mode)
    prompt = build_prompt(payload.question, sources, payload.history, mode)
    llm = get_llm()
    answer = llm.complete(SYSTEM_PROMPT, prompt).translate(_BRACKETS)
    cited = extract_citations(answer, len(sources))
    return QueryResponse(
        answer=answer,
        sources=sources,
        cited=cited,
        highlights=compute_highlights(answer, [s.text for s in sources], cited),
        model=llm.model,
        mode=mode,
    )


def stream_answer(payload: QueryRequest, owner: str) -> Iterator[tuple[str, dict]]:
    """End-to-end RAG, yielding (event, data) pairs for SSE delivery.

    Event order: one "sources" (retrieved chunks + model + mode, sent up
    front so the UI can render the verification panel immediately), then
    "delta" events carrying answer text, then a final "done" with the
    indices of the sources the finished answer cited and the highlight
    spans marking the sentences that back it.
    """
    mode = _resolve_mode(payload)
    sources = _retrieve(payload, owner, mode)
    llm = get_llm()
    yield (
        "sources",
        {
            "sources": [source.model_dump() for source in sources],
            "model": llm.model,
            "mode": mode,
        },
    )
    prompt = build_prompt(payload.question, sources, payload.history, mode)
    answer_parts: list[str] = []
    for text in llm.complete_stream(SYSTEM_PROMPT, prompt):
        text = text.translate(_BRACKETS)
        answer_parts.append(text)
        yield ("delta", {"text": text})
    answer = "".join(answer_parts)
    cited = extract_citations(answer, len(sources))
    highlights = compute_highlights(answer, [s.text for s in sources], cited)
    yield ("done", {"cited": cited, "highlights": highlights})
