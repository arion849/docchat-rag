"""Text extraction and chunking.

Responsible for turning an uploaded file into clean, overlapping text chunks
ready for embedding. PDF parsing uses pypdf, DOCX uses python-docx; TXT is
read directly.
"""

import io
import re

import docx
from pypdf import PdfReader

from app.config import settings

_SENTENCE_END = re.compile(r"[.!?](?=\s)")

DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def extract_text(file_bytes: bytes, content_type: str) -> str:
    """Extract raw text from a PDF, DOCX, or TXT byte stream."""
    if content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        raw = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    elif content_type == DOCX_CONTENT_TYPE:
        document = docx.Document(io.BytesIO(file_bytes))
        raw = "\n\n".join(p.text for p in document.paragraphs if p.text.strip())
    elif content_type == "text/plain":
        try:
            raw = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw = file_bytes.decode("latin-1")
    else:
        raise ValueError(f"Unsupported content type: {content_type}")
    return _normalize_whitespace(raw)


def chunk_text(
    text: str,
    chunk_size: int = settings.chunk_size,
    overlap: int = settings.chunk_overlap,
) -> list[str]:
    """Split text into overlapping character windows.

    Overlap preserves context across chunk boundaries so retrieval doesn't
    cut sentences in half. Within each window the split prefers a paragraph
    break, then a sentence end, then a space — falling back to a hard cut.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    text = text.strip()
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            cut = _best_cut(text[start:end])
            # Only honor a natural boundary in the second half of the window,
            # otherwise chunks degrade to fragments.
            if cut is not None and cut > chunk_size // 2:
                end = start + cut
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return chunks


def _best_cut(window: str) -> int | None:
    """Return the best end index for a chunk inside `window`, if any."""
    paragraph = window.rfind("\n\n")
    if paragraph != -1:
        return paragraph
    sentence_ends = [m.end() for m in _SENTENCE_END.finditer(window)]
    if sentence_ends:
        return sentence_ends[-1]
    space = window.rfind(" ")
    if space != -1:
        return space
    return None


def _normalize_whitespace(text: str) -> str:
    """Collapse noisy whitespace while preserving paragraph breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
