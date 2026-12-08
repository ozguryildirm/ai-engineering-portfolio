"""Verify a recorded queue evaluation against its labeled cases without running a model."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median


PROJECT = Path(__file__).resolve().parent
REVIEW = "request_review"
EVIDENCE_TOOLS = {"get_queue_snapshot", "read_triage_policy"}


def index_cases(items: list[dict], description: str) -> dict[str, dict]:
    if not isinstance(items, list) or not items:
        raise ValueError(f"{description} must be a non-empty list")
    result = {}
    for item in items:
        case_id = item["id"]
        if not isinstance(case_id, str) or not case_id or case_id in result:
            raise ValueError(f"Missing or duplicate {description} ID: {case_id!r}")
        result[case_id] = item
    return result


def verify_case(row: dict, expected: str, mode: str) -> dict:
    case_id = row["id"]
    if row["expected"] != expected:
        raise ValueError(f"{case_id}: recorded label differs from the case set")
    decision = row["decision"]
    action, status = decision["action"], decision["status"]
    if not all(isinstance(value, str) and value for value in (action, status, expected)):
        raise ValueError(f"{case_id}: expected non-empty action, status and label")
    correct = status == "ok" and action == expected
    if row["correct"] is not correct:
        raise ValueError(f"{case_id}: recorded correctness disagrees with the decision")
    trace = decision["toolTrace"]
    if not isinstance(trace, list) or not all(isinstance(tool, str) for tool in trace):
        raise ValueError(f"{case_id}: toolTrace must be a list of tool names")
    if mode == "ollama":
        used = set(trace)
        if used - EVIDENCE_TOOLS:
            raise ValueError(f"{case_id}: trace contains an unrecognized tool")
        if status == "ok" and not EVIDENCE_TOOLS.issubset(used):
            raise ValueError(f"{case_id}: successful model decision lacks required tool evidence")
    retries, elapsed = decision["retries"], row["elapsedMs"]
    if type(retries) is not int or retries < 0:
        raise ValueError(f"{case_id}: invalid retry count")
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError(f"{case_id}: invalid elapsed time")
    return {
        "id": case_id, "expected": expected, "action": action, "status": status, "correct": correct,
        "toolTrace": trace, "retries": retries, "elapsedMs": elapsed,
    }


def evaluate(record: dict, labeled_cases: list[dict]) -> tuple[dict, dict[str, dict]]:
    """Accept either the archived model run or JSON from the agent's eval command."""
    run = record["defaultRun"]["evaluation"] if "defaultRun" in record else record
    labels = index_cases(labeled_cases, "label")
    recorded = index_cases(run["results"], "result")
    if labels.keys() != recorded.keys():
        missing = sorted(labels.keys() - recorded.keys())
        extra = sorted(recorded.keys() - labels.keys())
        raise ValueError(f"Case IDs differ. Missing {missing}, unexpected {extra}")

    cases = {key: verify_case(recorded[key], item["expected"], run["mode"]) for key, item in labels.items()}
    rows = cases.values()
    counts = {
        "total": len(cases),
        "correct": sum(row["correct"] for row in rows),
        "errors": sum(row["status"] != "ok" for row in rows),
        "requiredReviews": sum(row["expected"] == REVIEW for row in rows),
        "correctReviews": sum(row["expected"] == REVIEW and row["correct"] for row in rows),
    }
    for field, measured in counts.items():
        if type(run[field]) is not int or run[field] != measured:
            raise ValueError(f"Recorded {field} is {run[field]!r}, recomputed {measured}")

    latencies = sorted(row["elapsedMs"] for row in rows)
    summary = {
        "mode": run["mode"],
        "model": run.get("model"),
        **counts,
        "statusCounts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "toolCalls": dict(sorted(Counter(tool for row in rows for tool in row["toolTrace"]).items())),
        "retries": sum(row["retries"] for row in rows),
        "latencyMs": {
            "observations": len(latencies),
            "median": round(median(latencies), 2),
            "p95NearestRank": latencies[math.ceil(0.95 * len(latencies)) - 1],
        },
    }
    return summary, cases


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, nargs="?", default=PROJECT / "results/qwen3-4b.json")
    parser.add_argument("--cases", type=Path, default=PROJECT / "data/cases.json", help="Labeled case set")
    parser.add_argument("--case", dest="case_id", help="Print one verified decision and its tool trace")
    args = parser.parse_args()
    try:
        record = json.loads(args.report.read_text(encoding="utf-8-sig"))
        labels = json.loads(args.cases.read_text(encoding="utf-8-sig"))
        summary, cases = evaluate(record, labels)
        if args.case_id is not None and args.case_id not in cases:
            raise ValueError(f"Unknown case ID: {args.case_id}")
        output = cases[args.case_id] if args.case_id is not None else summary
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Evaluation failed: {error}\n")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
