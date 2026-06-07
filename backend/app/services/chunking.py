"""Text extraction and chunking.

Responsible for turning an uploaded file into clean, overlapping text chunks
ready for embedding. PDF parsing uses pypdf; TXT is read directly.
"""

from app.config import settings


def extract_text(file_bytes: bytes, content_type: str) -> str:
    """Extract raw text from a PDF or TXT byte stream.

    TODO:
        - PDF: iterate pages with pypdf and join text.
        - TXT: decode utf-8 (fallback latin-1).
        - Normalize whitespace.
    """
    raise NotImplementedError


def chunk_text(
    text: str,
    chunk_size: int = settings.chunk_size,
    overlap: int = settings.chunk_overlap,
) -> list[str]:
    """Split text into overlapping character windows.

    Overlap preserves context across chunk boundaries so retrieval doesn't
    cut sentences in half.

    TODO:
        - Prefer splitting on paragraph/sentence boundaries when possible.
        - Return a list of non-empty chunk strings.
    """
    raise NotImplementedError
