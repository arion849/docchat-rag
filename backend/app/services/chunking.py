"""Text extraction and chunking.

Responsible for turning an uploaded file into clean, overlapping text chunks
ready for embedding. PDF parsing uses pypdf, DOCX uses python-docx; TXT is
read directly. Each chunk carries its character offset and (for PDFs) page
number so citations can point back into the original document.
"""

import io
import re
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass

import docx
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from app.config import settings

_SENTENCE_END = re.compile(r"[.!?](?=\s)")

DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


@dataclass(frozen=True)
class Chunk:
    """One chunk of document text plus where it sits in the document."""

    text: str
    start: int  # character offset in the full normalized text
    page: int | None  # 1-based page number (PDFs only)


def extract_pages(file_bytes: bytes, content_type: str) -> list[str]:
    """Extract normalized text per page; TXT and DOCX yield a single page."""
    if content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        raw_pages = [(page.extract_text() or "") for page in reader.pages]
    elif content_type == DOCX_CONTENT_TYPE:
        document = docx.Document(io.BytesIO(file_bytes))
        raw_pages = ["\n\n".join(_docx_blocks(document))]
    elif content_type == "text/plain":
        try:
            raw = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw = file_bytes.decode("latin-1")
        raw_pages = [raw]
    else:
        raise ValueError(f"Unsupported content type: {content_type}")
    return [_normalize_whitespace(page) for page in raw_pages]


def _docx_blocks(container) -> Iterator[str]:
    """Yield paragraphs and table rows in document order.

    `document.paragraphs` skips tables, which is where leases and policies
    tend to keep their fees and limits.
    """
    for block in container.iter_inner_content():
        if isinstance(block, Paragraph):
            if block.text.strip():
                yield block.text
            continue
        rows = []
        for row in block.rows:
            cells, seen = [], set()
            for cell in row.cells:
                if cell._tc in seen:  # merged cells repeat across the row
                    continue
                seen.add(cell._tc)
                text = " ".join(_docx_blocks(cell)).strip()
                if text:
                    cells.append(text)
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            yield "\n".join(rows)


def extract_text(file_bytes: bytes, content_type: str) -> str:
    """Extract raw text from a PDF, DOCX, or TXT byte stream."""
    return "\n\n".join(page for page in extract_pages(file_bytes, content_type) if page)


def chunk_document(
    pages: list[str],
    chunk_size: int = settings.chunk_size,
    overlap: int = settings.chunk_overlap,
    *,
    paginated: bool = False,
) -> list[Chunk]:
    """Chunk a document's pages while tracking each chunk's offset and page."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    # Join non-empty pages, remembering where each page begins in the joined
    # text so a chunk's start offset maps back to its page number.
    page_starts: list[int] = []
    page_numbers: list[int] = []
    parts: list[str] = []
    offset = 0
    for number, page in enumerate(pages, start=1):
        if not page.strip():
            continue
        if parts:
            offset += 2  # the "\n\n" joiner
        page_starts.append(offset)
        page_numbers.append(number)
        parts.append(page)
        offset += len(page)
    text = "\n\n".join(parts)

    chunks: list[Chunk] = []
    for start, end in _chunk_spans(text, chunk_size, overlap):
        page = (
            page_numbers[bisect_right(page_starts, start) - 1] if paginated else None
        )
        chunks.append(Chunk(text=text[start:end], start=start, page=page))
    return chunks


def chunk_text(
    text: str,
    chunk_size: int = settings.chunk_size,
    overlap: int = settings.chunk_overlap,
) -> list[str]:
    """Split text into overlapping character windows (text only)."""
    return [chunk.text for chunk in chunk_document([text], chunk_size, overlap)]


def _chunk_spans(text: str, chunk_size: int, overlap: int) -> list[tuple[int, int]]:
    """Return (start, end) spans of overlapping windows with clean boundaries.

    Within each window the end split prefers a paragraph break, then a
    sentence end, then a space — falling back to a hard cut. Each next start
    is snapped forward to a sentence (or word) start inside the overlap so
    chunks don't begin mid-sentence; the cost is slightly less overlap than
    configured.
    """
    spans: list[tuple[int, int]] = []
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
        span = _trimmed(text, start, end)
        if span is not None:
            spans.append(span)
        if end >= length:
            break
        start = _snap_to_clean_start(text, max(end - overlap, start + 1), end)
    return spans


def _snap_to_clean_start(text: str, start: int, end: int) -> int:
    """Advance a raw overlap offset to the next sentence (or word) start.

    `end - overlap` is an arbitrary character position and usually lands
    mid-sentence — even mid-word — which makes the displayed source passages
    read as fragments. Searching forward within [start, end) keeps as much
    overlap as possible while starting the chunk where a reader expects.
    """
    window = text[start:end]
    candidates: list[int] = []
    paragraph = window.find("\n\n")
    if paragraph != -1:
        candidates.append(paragraph + 2)
    sentence = _SENTENCE_END.search(window)
    if sentence is not None:
        candidates.append(sentence.end())
    if candidates:
        snapped = start + min(candidates)
    else:
        space = window.find(" ")
        if space != -1:
            snapped = start + space + 1
        elif end < len(text) and (text[end].isspace() or text[end - 1].isspace()):
            # No boundary inside the overlap, but the window itself was cut
            # at a natural break — give up the overlap and start cleanly.
            snapped = end
        else:
            return start
    while snapped < len(text) and text[snapped].isspace():
        snapped += 1
    return snapped if snapped < len(text) else start


def _trimmed(text: str, start: int, end: int) -> tuple[int, int] | None:
    """Shrink a span to exclude surrounding whitespace; None if empty."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return (start, end) if end > start else None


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
