"""Unit tests for text extraction and chunking (pure functions, offline)."""

import io

import docx
import pytest

from app.services.chunking import (
    DOCX_CONTENT_TYPE,
    chunk_document,
    chunk_text,
    extract_text,
)


# --- chunk_text ----------------------------------------------------------


def test_short_text_returns_single_chunk():
    assert chunk_text("Hello world.", chunk_size=100, overlap=20) == ["Hello world."]


def test_empty_text_returns_no_chunks():
    assert chunk_text("   \n\n  ", chunk_size=100, overlap=20) == []


def test_chunks_respect_size_and_overlap():
    text = "abcdefghij" * 100  # 1000 chars, no natural break points
    chunks = chunk_text(text, chunk_size=200, overlap=50)

    assert all(len(chunk) <= 200 for chunk in chunks)
    # Consecutive chunks share exactly the overlap region.
    for current, following in zip(chunks, chunks[1:]):
        assert current[-50:] == following[:50]
    # Nothing is lost: de-overlapped chunks reconstruct the original text.
    assert "".join(c[:150] for c in chunks[:-1]) + chunks[-1] == text


def test_prefers_paragraph_boundary():
    text = "x" * 120 + "\n\n" + "y" * 300
    chunks = chunk_text(text, chunk_size=200, overlap=20)
    assert chunks[0] == "x" * 120


def test_prefers_sentence_boundary_over_hard_cut():
    text = "A sentence ends here. " * 20  # ~440 chars, no paragraphs
    chunks = chunk_text(text, chunk_size=200, overlap=20)
    assert chunks[0].endswith(".")


def test_chunk_starts_are_sentence_aligned():
    """Overlap starts must snap to a sentence start, not a raw char offset."""
    sentences = ["First thing one.", "Second thing two.", "Third thing three."]
    text = " ".join(sentences * 10)
    chunks = chunk_text(text, chunk_size=120, overlap=40)

    assert len(chunks) > 3
    for chunk in chunks:
        assert chunk.split()[0] in {"First", "Second", "Third"}


def test_chunk_starts_fall_back_to_word_boundary():
    """Without sentence ends in the overlap, starts still avoid mid-word cuts."""
    text = "word " * 100
    chunks = chunk_text(text, chunk_size=120, overlap=30)

    assert len(chunks) > 2
    for chunk in chunks:
        assert chunk.startswith("word")


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError):
        chunk_text("some text", chunk_size=10, overlap=10)


def test_chunk_size_must_be_positive():
    with pytest.raises(ValueError):
        chunk_text("some text", chunk_size=0, overlap=0)


# --- chunk_document ------------------------------------------------------


def test_chunk_document_tracks_offsets_and_pages():
    pages = ["Alpha page one text.", "Beta page two text."]
    chunks = chunk_document(pages, chunk_size=25, overlap=5, paginated=True)

    assert chunks[0].text == "Alpha page one text."
    assert chunks[0].start == 0
    assert chunks[0].page == 1
    assert chunks[-1].text == "Beta page two text."
    assert chunks[-1].page == 2


def test_chunk_document_without_pagination_has_no_pages():
    chunks = chunk_document(["Some plain text."], chunk_size=100, overlap=10)
    assert all(chunk.page is None for chunk in chunks)


def test_chunk_document_skips_empty_pages_but_keeps_numbering():
    pages = ["Alpha page one text.", "", "Gamma page three text."]
    chunks = chunk_document(pages, chunk_size=25, overlap=5, paginated=True)
    assert chunks[0].page == 1
    assert chunks[-1].page == 3


# --- extract_text --------------------------------------------------------


def test_extract_txt_utf8():
    assert extract_text("héllo wörld".encode(), "text/plain") == "héllo wörld"


def test_extract_txt_latin1_fallback():
    assert extract_text(b"caf\xe9", "text/plain") == "café"


def test_extract_normalizes_whitespace():
    raw = b"first   line\t here\r\n\r\n\r\n\r\nsecond  paragraph  "
    assert extract_text(raw, "text/plain") == "first line here\n\nsecond paragraph"


def test_extract_docx_paragraphs():
    document = docx.Document()
    document.add_paragraph("First paragraph.")
    document.add_paragraph("")  # empty paragraphs are skipped
    document.add_paragraph("Second paragraph.")
    buffer = io.BytesIO()
    document.save(buffer)

    extracted = extract_text(buffer.getvalue(), DOCX_CONTENT_TYPE)
    assert extracted == "First paragraph.\n\nSecond paragraph."


def test_extract_rejects_unknown_content_type():
    with pytest.raises(ValueError):
        extract_text(b"data", "application/json")


def test_docx_tables_are_extracted_in_document_order():
    """Fees often live in tables; merged cells must not repeat their text."""
    import io

    import docx

    from app.services import chunking

    document = docx.Document()
    document.add_paragraph("Before.")
    table = document.add_table(2, 2)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Fees"
    table.cell(1, 0).text = "Late penalty"
    table.cell(1, 1).text = "$975"
    document.add_paragraph("After.")
    buffer = io.BytesIO()
    document.save(buffer)

    [text] = chunking.extract_pages(buffer.getvalue(), chunking.DOCX_CONTENT_TYPE)
    assert text == "Before.\n\nFees\nLate penalty | $975\n\nAfter."
