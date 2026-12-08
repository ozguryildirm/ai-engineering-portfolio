"""Find a cited runbook passage or evaluate a retriever on labeled questions."""

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError

from retrieval import BM25, Dense, Hit, Passage, load_passages


PROJECT = Path(__file__).resolve().parent
DEFAULT_MODEL = "all-minilm:22m"


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    source: str | None


def load_questions(split: str, passages: list[Passage]) -> list[Question]:
    path = PROJECT / "data" / f"{split}.json"
    cases = [Question(**row) for row in json.loads(path.read_text(encoding="utf-8"))]
    sources = {p.source for p in passages}
    if not cases or len({q.id for q in cases}) != len(cases):
        raise ValueError(f"{split} must contain unique question IDs")
    if any(not q.question.strip() or (q.source is not None and q.source not in sources) for q in cases):
        raise ValueError(f"{split} contains an empty question or unknown source")
    return cases


def select(hits: list[Hit], cutoff: float) -> Hit | None:
    return hits[0] if hits and hits[0].score >= cutoff else None


def summarize(questions: list[Question], rankings: list[list[Hit]], cutoff: float) -> dict:
    supported = sum(q.source is not None for q in questions)
    unsupported = len(questions) - supported
    recalled = cited = abstained = 0
    rows = []
    for question, hits in zip(questions, rankings, strict=True):
        top = select(hits, cutoff)
        source = top.passage.source if top else None
        first_three = [h.passage.source for h in hits[:3]]
        if question.source is None:
            abstained += source is None
        else:
            recalled += question.source in first_three
            cited += question.source == source
        rows.append({"id": question.id, "expected": question.source, "cited": source, "top_three": first_three})
    return {
        "answerable": supported,
        "unanswerable": unsupported,
        "recalled_at_3": recalled,
        "correct_citations": cited,
        "correct_abstentions": abstained,
        "cases": rows,
    }


def calibrate(questions: list[Question], rankings: list[list[Hit]]) -> float:
    """Maximize equally weighted supported and unsupported accuracy on development data."""
    scores = sorted({hits[0].score for hits in rankings if hits})
    if not scores:
        raise ValueError("Calibration requires at least one scored passage")
    cutoffs = [scores[0], *((a + b) / 2 for a, b in zip(scores, scores[1:])), math.nextafter(scores[-1], math.inf)]
    best_key = None
    best_cutoff = cutoffs[0]
    for cutoff in cutoffs:
        result = summarize(questions, rankings, cutoff)
        if not result["answerable"] or not result["unanswerable"]:
            raise ValueError("Calibration needs both supported and unsupported examples")
        # Multiplying by the two denominators avoids floating-point ties in the objective.
        objective = result["correct_citations"] * result["unanswerable"] + result["correct_abstentions"] * result["answerable"]
        key = (objective, cutoff)
        if best_key is None or key > best_key:
            best_key, best_cutoff = key, cutoff
    return best_cutoff


def run() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=("bm25", "dense"), default="bm25")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama embedding model for dense retrieval")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("eval", help="Calibrate on development questions, then score held-out questions")
    ask = commands.add_parser("ask", help="Return a passage with its source, or abstain")
    ask.add_argument("question")
    args = parser.parse_args()
    if args.command == "ask" and not args.question.strip():
        parser.error("Provide a non-empty question")
    passages = load_passages(PROJECT / "runbooks")
    engine = BM25(passages) if args.method == "bm25" else Dense(passages, args.model)
    development = load_questions("development", passages)
    dev_rankings = engine.rank([q.question for q in development])
    cutoff = calibrate(development, dev_rankings)
    report = {"method": args.method, "model": args.model if args.method == "dense" else None, "cutoff": cutoff}

    if args.command == "ask":
        hits = engine.rank([args.question])[0]
        top = select(hits, cutoff)
        report.update(
            status="answered" if top else "insufficient_evidence",
            answer=top.passage.text if top else None,
            source=top.passage.source if top else None,
        )
    else:
        held_out = load_questions("held-out", passages)
        if {q.id for q in development} & {q.id for q in held_out}:
            raise ValueError("Development and held-out question IDs must be disjoint")
        if {q.question.casefold() for q in development} & {q.question.casefold() for q in held_out}:
            raise ValueError("Development and held-out questions must be distinct")
        report["development"] = summarize(development, dev_rankings, cutoff)
        report["held_out"] = summarize(held_out, engine.rank([q.question for q in held_out]), cutoff)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        run()
    except (OSError, URLError, ValueError, KeyError) as error:
        sys.exit(f"Retrieval failed: {error}")
