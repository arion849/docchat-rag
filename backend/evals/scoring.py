"""Pure scoring functions: no I/O, no models, so they are easy to test."""

import re

# gpt-oss likes typographic characters ("8\u202fweeks", "don\u2019t"); fold them to
# ASCII so formatting never decides whether an answer is right.
_FOLD = str.maketrans(
    {
        "\u2019": "'",
        "\u2018": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
    }
)

_REFUSAL_RE = re.compile(
    r"\b(?:don't|do not|cannot|can't|could not|couldn't) (?:know|find|answer|determine|tell)\b"
    r"|\b(?:doesn't|does not|don't|do not|isn't|is not|aren't|are not|not) "
    r"(?:\w+ )?(?:mention|specif|state|include|provide|contain|say|cover|address|list|given)"
    r"|\bno (?:information|mention|details?)\b"
)


def normalize(text: str) -> str:
    """Lowercase, fold typography, drop thousands commas, collapse whitespace."""
    text = " ".join(text.translate(_FOLD).lower().split())
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)


def evidence_rank(evidence: list[str], passages: list[str]) -> int | None:
    """Return the 1-based rank by which every evidence phrase has appeared.

    A question that needs two passages only counts once both are in, because
    the model can't answer it fully with one. None = never all found.
    """
    texts = [normalize(passage) for passage in passages]
    ranks = []
    for phrase in evidence:
        target = normalize(phrase)
        rank = next((i for i, text in enumerate(texts, 1) if target in text), None)
        if rank is None:
            return None
        ranks.append(rank)
    return max(ranks)


def hit_rate(ranks: list[int | None], k: int) -> float:
    """Share of questions whose evidence is all within the top k."""
    return sum(rank is not None and rank <= k for rank in ranks) / len(ranks)


def mean_reciprocal_rank(ranks: list[int | None]) -> float:
    return sum(1 / rank for rank in ranks if rank is not None) / len(ranks)


def has_facts(answer: str, facts: list[list[str]]) -> bool:
    """True when the answer states every fact, in any of its accepted wordings."""
    text = normalize(answer)
    return all(
        any(
            re.search(rf"(?<!\w){re.escape(normalize(option))}(?!\w)", text)
            for option in options
        )
        for options in facts
    )


def is_refusal(answer: str) -> bool:
    """True when the answer says the document doesn't cover the question."""
    return _REFUSAL_RE.search(normalize(answer)) is not None


def citations_supported(
    evidence: list[str], sources: list[str], cited: list[int]
) -> bool:
    """True when the cited passages between them contain all the evidence."""
    return evidence_rank(evidence, [sources[i] for i in cited]) is not None
