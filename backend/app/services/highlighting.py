"""Locate the exact sentences in each cited passage that back the answer.

After generation finishes, each cited source gets character spans marking
the chunk sentences whose content the answer reuses, so the frontend can
highlight the supporting lines instead of asking the user to re-read the
whole passage. Matching is purely lexical (content-word overlap between
answer sentences and chunk sentences) — deterministic, testable, and free:
no extra LLM call per question.
"""

import re

# A chunk sentence is highlighted when its overlap with some answer sentence
# reaches this share of either side's (weighted) content words. Grounded
# answers reuse the document's own wording, so overlap runs high for genuine
# support and low for sentences that merely share a topic.
SUPPORT_THRESHOLD = 0.6

# Answer sentences with fewer content words than this ("Yes.", "It does.")
# match too promiscuously to be trusted as evidence anchors.
MIN_CONTENT_TOKENS = 2

# Sentence boundaries: punctuation followed by whitespace. Same convention
# the chunker uses to align chunk edges, so spans line up with how passages
# read in the verification panel.
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")

_CITATION = re.compile(r"\[\s*sources?\b([^\]]*)\]", re.IGNORECASE)

_WORD = re.compile(r"[A-Za-z0-9$]+")

# Minimal English stopword list — just enough that glue words don't count
# as evidence. Document-specific words are what we want to match on.
_STOPWORDS = frozenset(
    """a an and are as at be been but by can could did do does for from had has
    have he her his how i if in into is it its may might must no not of on or
    our she should so than that the their them then there these they this those
    to was we were what when where which who will with would you your""".split()
)


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """Split text into sentence (start, end) character spans."""
    spans: list[tuple[int, int]] = []
    start = 0
    for match in _SENTENCE_BREAK.finditer(text):
        spans.append((start, match.start()))
        start = match.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _content_tokens(text: str) -> dict[str, int]:
    """Lowercased content words -> weight. Numbers weigh double: a figure
    like $75 appearing in both answer and passage is strong evidence."""
    tokens: dict[str, int] = {}
    for word in _WORD.findall(text.lower()):
        if word in _STOPWORDS:
            continue
        tokens[word] = 2 if any(ch.isdigit() for ch in word) else 1
    return tokens


def _token_match(token: str, other: str) -> bool:
    """Equal, or related by inflection: one is a prefix of the other
    ("cat"/"cats") or they share a 5-character stem ("incurs"/"incurred")."""
    if token == other:
        return True
    short, long = sorted((token, other), key=len)
    if len(short) >= 3 and long.startswith(short):
        return True
    return len(short) >= 5 and token[:5] == other[:5]


def _token_in(token: str, tokens: dict[str, int]) -> bool:
    return token in tokens or any(_token_match(token, other) for other in tokens)


def _recall(src: dict[str, int], dst: dict[str, int]) -> float:
    """Share of src's weighted content words found in dst; 0 when src is
    too short ("Yes.", "It does.") to mean anything."""
    total = sum(src.values())
    if len(src) < MIN_CONTENT_TOKENS or total == 0:
        return 0.0
    hit = sum(weight for token, weight in src.items() if _token_in(token, dst))
    return hit / total


def _support(answer_tokens: dict[str, int], chunk_tokens: dict[str, int]) -> float:
    """How strongly a chunk sentence supports an answer sentence.

    The max of two directions: the answer sentence restates this line
    (answer content found in the chunk sentence), or the answer sentence
    absorbed this line into a longer synthesis (chunk content found in the
    answer sentence).
    """
    return max(
        _recall(answer_tokens, chunk_tokens),
        _recall(chunk_tokens, answer_tokens),
    )


def _answer_sentences(answer: str) -> list[tuple[dict[str, int], set[int]]]:
    """Break the answer into (content tokens, attributed source indices).

    A sentence carrying [Source N] markers is evidence-matched only against
    those sources; a sentence without markers could come from any cited
    source (models often put one marker at the end of a multi-sentence
    point), so it gets an empty set meaning "match against all".
    """
    sentences: list[tuple[dict[str, int], set[int]]] = []
    for start, end in _sentence_spans(answer):
        sentence = answer[start:end]
        attributed = {
            int(num) - 1
            for match in _CITATION.finditer(sentence)
            for num in re.findall(r"\d+", match.group(1))
        }
        tokens = _content_tokens(_CITATION.sub(" ", sentence))
        if len(tokens) >= MIN_CONTENT_TOKENS:
            sentences.append((tokens, attributed))
    return sentences


def _merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Sort spans and merge any that touch or overlap."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def compute_highlights(
    answer: str, source_texts: list[str], cited: list[int]
) -> list[list[tuple[int, int]]]:
    """Character spans of the sentences in each source that back the answer.

    Returns a list parallel to source_texts; entries for sources the answer
    didn't draw on are empty. When the answer has no usable inline citations
    every source is considered (mirroring the frontend's fallback of showing
    all retrieved passages).
    """
    considered = set(cited) if cited else set(range(len(source_texts)))
    answer_sentences = _answer_sentences(answer)
    highlights: list[list[tuple[int, int]]] = []
    for i, text in enumerate(source_texts):
        if i not in considered:
            highlights.append([])
            continue
        spans = [
            (start, end)
            for start, end in _sentence_spans(text)
            if any(
                (not attributed or i in attributed)
                and _support(tokens, _content_tokens(text[start:end]))
                >= SUPPORT_THRESHOLD
                for tokens, attributed in answer_sentences
            )
        ]
        highlights.append(_merge(spans))
    return highlights
