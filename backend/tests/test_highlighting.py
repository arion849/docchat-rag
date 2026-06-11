"""Tests for answer-span highlighting (lexical evidence matching)."""

from app.services.highlighting import compute_highlights

LEASE_CHUNK = (
    "SECTION 2 — RENT AND PAYMENT. Monthly rent is $1,450, due on the first "
    "(1st) day of each calendar month. Rent received after the fifth (5th) "
    "day of the month is considered late and incurs a late fee of $75. "
    "Payments may be made by bank transfer, certified check, or through the "
    "resident portal."
)


def test_highlights_the_supporting_sentence():
    """The sentence whose wording the answer reuses gets a span; others don't."""
    answer = "The late fee is $75 [Source 1]."
    [spans] = compute_highlights(answer, [LEASE_CHUNK], cited=[0])
    assert len(spans) == 1
    start, end = spans[0]
    highlighted = LEASE_CHUNK[start:end]
    assert "late fee of $75" in highlighted
    assert "bank transfer" not in highlighted
    assert "Monthly rent" not in highlighted


def test_tolerates_inflection_drift():
    """'incurred' in the answer should still match 'incurs' in the passage."""
    answer = (
        "A $75 late fee is incurred when rent is received after the fifth "
        "(5th) day of the month [Source 1]."
    )
    [spans] = compute_highlights(answer, [LEASE_CHUNK], cited=[0])
    assert any("incurs a late fee" in LEASE_CHUNK[s:e] for s, e in spans)


def test_unsupported_answer_highlights_nothing():
    """An answer about content absent from the passage produces no spans."""
    answer = "Tenants must water the garden every Sunday [Source 1]."
    assert compute_highlights(answer, [LEASE_CHUNK], cited=[0]) == [[]]


def test_markers_scope_matching_to_the_cited_source():
    """A sentence citing [Source 2] must not light up Source 1's text."""
    other_chunk = "SECTION 9 — PETS. One cat is allowed with a $200 deposit."
    answer = "Rent is $1,450 monthly [Source 1]. One cat is allowed with a $200 deposit [Source 2]."
    one, two = compute_highlights(answer, [LEASE_CHUNK, other_chunk], cited=[0, 1])
    assert any("Monthly rent is $1,450" in LEASE_CHUNK[s:e] for s, e in one)
    assert not any("cat" in LEASE_CHUNK[s:e] for s, e in one)
    assert any("One cat is allowed" in other_chunk[s:e] for s, e in two)


def test_uncited_sources_get_empty_spans():
    """Sources outside `cited` are skipped but keep their slot (parallel lists)."""
    answer = "The late fee is $75 [Source 1]."
    spans = compute_highlights(answer, [LEASE_CHUNK, "Unrelated text."], cited=[0])
    assert len(spans) == 2
    assert spans[1] == []


def test_no_citations_falls_back_to_all_sources():
    """Without inline markers every source is considered, matching the UI."""
    answer = "The late fee is $75."
    [spans] = compute_highlights(answer, [LEASE_CHUNK], cited=[])
    assert any("late fee of $75" in LEASE_CHUNK[s:e] for s, e in spans)


def test_adjacent_sentences_merge_into_one_span():
    """Back-to-back supporting sentences come out as a single merged span."""
    chunk = (
        "The deposit is $500. It is refundable within 30 days. Keys are due at noon."
    )
    answer = "The deposit is $500 and is refundable within 30 days [Source 1]."
    [spans] = compute_highlights(answer, [chunk], cited=[0])
    assert len(spans) == 1
    start, end = spans[0]
    assert chunk[start:end] == "The deposit is $500. It is refundable within 30 days."
