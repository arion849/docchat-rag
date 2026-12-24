"""Score DocChat against evals/questions.json. Run from backend/:

    python -m evals.run retrieval            # free, no API key
    python -m evals.run retrieval --check    # also fail if worse than baseline.json
    python -m evals.run answers              # calls the configured LLM

Both go through the same functions as the live app, against a throwaway
Chroma store.
"""

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

from app.config import settings
from app.llm.base import is_quota_error
from app.models.schemas import QueryRequest
from app.services import chunking, embeddings, rag, vector_store
from evals import scoring

EVALS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVALS_DIR.parent
BASELINE_PATH = EVALS_DIR / "baseline.json"
OWNER = "evaluation"
METRICS = ("hit@1", "hit@3", "hit@5", "mrr")
SCOPES = {"one document": True, "all documents": False}


def load_dataset() -> dict:
    return json.loads((EVALS_DIR / "questions.json").read_text(encoding="utf-8"))


def ingest(documents: dict[str, str]) -> int:
    """Chunk, embed and store each document; return the total chunk count."""
    total = 0
    for document_id, path in documents.items():
        pages = chunking.extract_pages((BACKEND_DIR / path).read_bytes(), "text/plain")
        chunks = chunking.chunk_document(pages)
        vectors = embeddings.embed_texts([chunk.text for chunk in chunks])
        vector_store.add_chunks(
            document_id, chunks, vectors, Path(path).name, owner=OWNER
        )
        total += len(chunks)
    return total


def to_request(item: dict, scoped: bool = True) -> QueryRequest:
    return QueryRequest(
        question=item["question"],
        document_id=item["document"] if scoped else None,
        history=item.get("history", []),
        mode="qa",
    )


# --- Retrieval ---------------------------------------------------------------


def evaluate_retrieval(questions: list[dict], num_chunks: int) -> dict:
    """Rank every chunk for every question, in both search scopes."""
    answerable = [q for q in questions if q["type"] != "unanswerable"]
    report: dict = {"scopes": {}, "misses": []}
    for scope, scoped in SCOPES.items():
        ranks = {}
        for item in answerable:
            hits = rag.search(to_request(item, scoped), OWNER, top_k=num_chunks)
            rank = scoring.evidence_rank(item["evidence"], [h["text"] for h in hits])
            ranks[item["id"]] = rank
            if rank is None or rank > settings.top_k:
                report["misses"].append(
                    {"scope": scope, "question": item["question"], "rank": rank}
                )
        values = list(ranks.values())
        by_type: dict[str, list] = {}
        for item in answerable:
            by_type.setdefault(item["type"], []).append(ranks[item["id"]])
        report["scopes"][scope] = {
            "questions": len(values),
            "hit@1": round(scoring.hit_rate(values, 1), 3),
            "hit@3": round(scoring.hit_rate(values, 3), 3),
            "hit@5": round(scoring.hit_rate(values, 5), 3),
            "mrr": round(scoring.mean_reciprocal_rank(values), 3),
            "hit@3 by type": {
                kind: [sum(r is not None and r <= 3 for r in group), len(group)]
                for kind, group in by_type.items()
            },
        }
    top_scores: dict[bool, list[float]] = {True: [], False: []}
    for item in questions:
        hits = rag.search(to_request(item), OWNER, top_k=1)
        top_scores[item["type"] != "unanswerable"].append(hits[0]["score"])
    report["top_score"] = {
        name: {
            "min": min(top_scores[key]),
            "median": round(statistics.median(top_scores[key]), 4),
            "max": max(top_scores[key]),
        }
        for name, key in (("answerable", True), ("unanswerable", False))
    }
    return report


def format_retrieval(report: dict) -> str:
    lines = [
        "| Search scope | Questions | Hit@1 | Hit@3 | Hit@5 | MRR |",
        "|---|---|---|---|---|---|",
    ]
    for scope, m in report["scopes"].items():
        lines.append(
            f"| {scope.capitalize()} | {m['questions']} | {m['hit@1']:.0%} "
            f"| {m['hit@3']:.0%} | {m['hit@5']:.0%} | {m['mrr']:.2f} |"
        )
    kinds = list(next(iter(report["scopes"].values()))["hit@3 by type"])
    lines += [
        "",
        "| Hit@3 by question type | " + " | ".join(kinds) + " |",
        "|---|" + "---|" * len(kinds),
    ]
    for scope, m in report["scopes"].items():
        cells = [f"{hit}/{total}" for hit, total in m["hit@3 by type"].values()]
        lines.append(f"| {scope.capitalize()} | " + " | ".join(cells) + " |")
    lines += ["", "Top match score, one document:"]
    for name, s in report["top_score"].items():
        lines.append(
            f"- {name}: {s['min']:.2f} to {s['max']:.2f}, median {s['median']:.2f}"
        )
    lines += ["", f"Evidence not in the top {settings.top_k}:"]
    for miss in report["misses"]:
        lines.append(f"- [{miss['scope']}] {miss['question']} (rank {miss['rank']})")
    return "\n".join(lines)


def find_regressions(report: dict, baseline: dict) -> list[str]:
    """Compare with the committed baseline, allowing one question of drift.

    ONNX rounds slightly differently between CPUs, which can swap two nearly
    tied passages without anything having changed.
    """
    problems = []
    for scope, expected in baseline.items():
        actual = report["scopes"][scope]
        slack = 1 / actual["questions"] + 0.001  # metrics are stored rounded
        for metric in METRICS:
            if actual[metric] < expected[metric] - slack:
                problems.append(
                    f"{scope} {metric}: {actual[metric]} (baseline {expected[metric]})"
                )
    return problems


# --- Answers -----------------------------------------------------------------


def score_answer(item: dict, answer: str, sources: list[str], cited: list[int]) -> dict:
    result = {"id": item["id"], "type": item["type"], "question": item["question"]}
    if item["type"] == "unanswerable":
        result["correct"] = scoring.is_refusal(answer)
    else:
        result["retrieved"] = (
            scoring.evidence_rank(item["evidence"], sources) is not None
        )
        result["correct"] = scoring.has_facts(answer, item["facts"])
        result["cited"] = scoring.citations_supported(item["evidence"], sources, cited)
    return result | {"answer": answer}


def evaluate_answers(questions: list[dict], delay: float) -> tuple[list[dict], bool]:
    """Ask the real LLM; return results and whether every question was asked."""
    results = []
    for i, item in enumerate(questions):
        if i:
            time.sleep(delay)
        try:
            response = rag.answer_question(to_request(item), OWNER)
        except Exception as exc:
            if not is_quota_error(exc):
                raise
            print(f"Quota reached after {len(results)} questions: {exc}")
            return results, False
        result = score_answer(
            item, response.answer, [s.text for s in response.sources], response.cited
        )
        results.append(result)
        print(f"{'ok  ' if result['correct'] else 'FAIL'} {item['question']}")
    return results, True


def format_answers(results: list[dict], total: int) -> str:
    answerable = [r for r in results if r["type"] != "unanswerable"]
    unanswerable = [r for r in results if r["type"] == "unanswerable"]

    def share(rows: list[dict], key: str) -> str:
        return f"{sum(r[key] for r in rows)}/{len(rows)}" if rows else "n/a"

    supplied = [r for r in answerable if r["retrieved"]]
    lines = [
        f"{len(results)} of {total} questions asked, model {settings.active_model}",
        "",
        "| Measure | Result |",
        "|---|---|",
        f"| Correct answer | {share(answerable, 'correct')} |",
        f"| Correct answer when retrieval found the evidence | {share(supplied, 'correct')} |",
        f"| Cited passages contain the evidence | {share(answerable, 'cited')} |",
        f'| Says "I don\'t know" when the document has no answer | {share(unanswerable, "correct")} |',
    ]
    return "\n".join(lines)


# --- Command line ------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.run")
    commands = parser.add_subparsers(dest="command", required=True)
    retrieval = commands.add_parser("retrieval", help="score passage retrieval")
    retrieval.add_argument("--check", action="store_true", help="fail on regression")
    retrieval.add_argument(
        "--update-baseline", action="store_true", help="save these scores"
    )
    retrieval.add_argument("--markdown", type=Path, help="append the report to a file")
    answers = commands.add_parser("answers", help="score real LLM answers")
    answers.add_argument(
        "--delay", type=float, default=12, help="seconds between questions"
    )
    answers.add_argument("--limit", type=int, help="only ask the first N questions")
    answers.add_argument("--output", type=Path, default=EVALS_DIR / "answers.json")
    args = parser.parse_args()

    dataset = load_dataset()
    questions = dataset["questions"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        settings.chroma_persist_dir = directory
        num_chunks = ingest(dataset["documents"])

        if args.command == "answers":
            selected = questions[: args.limit]
            results, finished = evaluate_answers(selected, args.delay)
            args.output.write_text(
                json.dumps(
                    {"model": settings.active_model, "results": results},
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            print("\n" + format_answers(results, len(questions)))
            print(f"\nFull answers saved to {args.output}")
            return 0 if finished else 1

        report = evaluate_retrieval(questions, num_chunks)

    text = format_retrieval(report)
    print(text)
    if args.markdown:
        with args.markdown.open("a", encoding="utf-8") as file:
            file.write(f"## Retrieval evaluation\n\n{text}\n")
    if args.update_baseline:
        baseline = {
            scope: {metric: scores[metric] for metric in METRICS}
            for scope, scores in report["scopes"].items()
        }
        BASELINE_PATH.write_text(json.dumps(baseline, indent=2) + "\n")
    if args.check:
        baseline = json.loads(BASELINE_PATH.read_text())
        problems = find_regressions(report, baseline)
        if problems:
            print("\nRetrieval got worse:\n- " + "\n- ".join(problems))
            return 1
        print("\nNo regression against baseline.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
