"""Checks on the evaluation suite itself: a wrong label or a lenient scorer
would make every reported number meaningless. No model or LLM needed.
"""

import pytest

from app.models.schemas import QueryRequest, QueryResponse, SourceChunk
from app.services import chunking, rag
from evals import run, scoring

DATASET = run.load_dataset()
QUESTIONS = DATASET["questions"]
ANSWERABLE = [q for q in QUESTIONS if q["type"] != "unanswerable"]


@pytest.fixture(scope="module")
def chunks() -> dict[str, list[str]]:
    result = {}
    for document_id, path in DATASET["documents"].items():
        pages = chunking.extract_pages(
            (run.BACKEND_DIR / path).read_bytes(), "text/plain"
        )
        result[document_id] = [chunk.text for chunk in chunking.chunk_document(pages)]
    return result


def test_question_ids_are_unique():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("item", QUESTIONS, ids=lambda q: q["id"])
def test_questions_are_valid(item):
    run.to_request(item)
    assert item["document"] in DATASET["documents"]
    assert ("history" in item) == (item["type"] == "follow-up")
    if item["type"] == "multi":
        assert len(item["evidence"]) > 1


@pytest.mark.parametrize("item", ANSWERABLE, ids=lambda q: q["id"])
def test_evidence_is_unambiguous_and_states_the_facts(item, chunks):
    source = scoring.normalize(
        (run.BACKEND_DIR / DATASET["documents"][item["document"]]).read_text("utf-8")
    )
    for phrase in item["evidence"]:
        assert source.count(scoring.normalize(phrase)) == 1
        other = [c for doc, cs in chunks.items() if doc != item["document"] for c in cs]
        assert scoring.evidence_rank([phrase], other) is None
    # Every phrase must survive chunking, or no retriever could ever find it.
    assert scoring.evidence_rank(item["evidence"], chunks[item["document"]])
    # An answer copied from the document must count as correct.
    assert scoring.has_facts(source, item["facts"])


def test_evidence_rank_needs_every_phrase():
    passages = ["rent is\n$1,450", "nothing", "late fee of $75"]
    assert scoring.evidence_rank(["Rent is $1,450"], passages) == 1
    assert scoring.evidence_rank(["rent is $1,450", "fee of $75"], passages) == 3
    assert scoring.evidence_rank(["rent is $1,450", "absent"], passages) is None


def test_ranking_metrics():
    ranks = [1, 4, None, 2]
    assert scoring.hit_rate(ranks, 3) == 0.5
    assert scoring.hit_rate(ranks, 5) == 0.75
    assert scoring.mean_reciprocal_rank(ranks) == pytest.approx(1.75 / 4)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("The fee is $300 per pet.", True),
        ("It costs $300.", True),
        ("The fee is $3000.", False),
        ("There is a fee.", False),
    ],
)
def test_has_facts_matches_whole_values(answer, expected):
    assert scoring.has_facts(answer, [["$300"]]) is expected


def test_has_facts_ignores_typography_and_accepts_any_wording():
    assert scoring.has_facts("You need 8\u202fweeks", [["8 weeks", "eight weeks"]])
    assert scoring.has_facts("Rent is $1450", [["$1,450"]])
    assert not scoring.has_facts("Only $35", [["$35"], ["$60"]])


@pytest.mark.parametrize(
    "answer",
    [
        "I don't know.",
        "I don\u2019t know based on the document.",
        "The lease does not mention a swimming pool.",
        "The context doesn't provide a wifi password.",
        "The number of bedrooms is not specified in the lease.",
        "There is no information about a pension.",
    ],
)
def test_refusals_are_recognised(answer):
    assert scoring.is_refusal(answer)


@pytest.mark.parametrize(
    "answer",
    [
        "The pool opens at 9 AM.",
        "The capital of France is Paris.",
        "No. Cash payments are not accepted [Source 1].",
    ],
)
def test_real_answers_are_not_refusals(answer):
    assert not scoring.is_refusal(answer)


def test_citations_must_point_at_the_evidence():
    sources = ["late fee of $75", "pets"]
    assert scoring.citations_supported(["fee of $75"], sources, [0])
    assert not scoring.citations_supported(["fee of $75"], sources, [1])
    assert not scoring.citations_supported(["fee of $75"], sources, [])


def test_regression_check_allows_one_question_of_drift():
    metrics = {"hit@1": 0.5, "hit@3": 0.8, "hit@5": 0.9, "mrr": 0.7}
    report = {"scopes": {"one document": {**metrics, "questions": 10, "hit@3": 0.7}}}
    assert run.find_regressions(report, {"one document": metrics}) == []
    report["scopes"]["one document"]["hit@3"] = 0.6
    assert len(run.find_regressions(report, {"one document": metrics})) == 1


def test_answers_stop_cleanly_when_the_quota_runs_out(monkeypatch):
    class QuotaError(Exception):
        status_code = 429

    def fake_answer(payload: QueryRequest, owner: str) -> QueryResponse:
        if payload.question != ANSWERABLE[0]["question"]:
            raise QuotaError("limit")
        text = ANSWERABLE[0]["evidence"][0]
        source = SourceChunk(text=text, score=0.9, chunk_index=0, document_id="lease")
        return QueryResponse(
            answer=f"{text} [Source 1]", sources=[source], cited=[0], model="fake"
        )

    monkeypatch.setattr(rag, "answer_question", fake_answer)
    results, finished = run.evaluate_answers(ANSWERABLE[:2], delay=0)
    assert not finished
    assert len(results) == 1
    assert results[0]["correct"] and results[0]["cited"]
    assert "1 of 2 questions asked" in run.format_answers(results, 2)
