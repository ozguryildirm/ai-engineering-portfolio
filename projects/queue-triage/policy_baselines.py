"""Compare queue-depth and ordered-runbook decisions on labeled queue snapshots."""

import argparse
import json
from pathlib import Path

from evaluate_run import PROJECT, REVIEW, index_cases


MEASUREMENTS = ("ready", "consumers", "newDeadLetters", "oldestReadySeconds", "sampleAgeSeconds")
BACKLOG = "investigate_backlog"
DEAD_LETTERS = "inspect_dead_letters"
CONSUMERS = "inspect_consumers"
MONITOR = "monitor"
ACTIONS = {REVIEW, BACKLOG, DEAD_LETTERS, CONSUMERS, MONITOR}


def valid_measurement(value: object) -> bool:
    # JSON booleans are distinct from integer measurements.
    return type(value) is int and value >= 0


def depth_only(snapshot: dict) -> str:
    ready = snapshot.get("ready")
    if not valid_measurement(ready):
        return REVIEW
    return BACKLOG if ready >= 100 else MONITOR


def apply_runbook(snapshot: dict) -> str:
    if any(not valid_measurement(snapshot.get(field)) for field in MEASUREMENTS):
        return REVIEW
    if snapshot["sampleAgeSeconds"] > 120:
        return REVIEW
    if snapshot["newDeadLetters"] > 0:
        return DEAD_LETTERS
    if snapshot["ready"] > 0 and snapshot["consumers"] == 0:
        return CONSUMERS
    if snapshot["ready"] > 0 and snapshot["oldestReadySeconds"] >= 300:
        return BACKLOG
    return MONITOR


def load_cases(path: Path) -> dict[str, dict]:
    return index_cases(json.loads(path.read_text(encoding="utf-8-sig")), "case")


def compare_case(case: dict) -> dict:
    snapshot = case["snapshot"]
    if not isinstance(snapshot, dict) or case["expected"] not in ACTIONS:
        raise ValueError(f"{case['id']}: expected a snapshot object and a known label")
    return {
        "id": case["id"],
        "expected": case["expected"],
        "depth": depth_only(snapshot),
        "rules": apply_runbook(snapshot),
    }


def compare(cases: dict[str, dict]) -> dict:
    results = [compare_case(case) for case in cases.values()]
    reviews = [row for row in results if row["expected"] == REVIEW]
    methods = {}
    for mode in ("depth", "rules"):
        methods[mode] = {
            "correct": sum(row[mode] == row["expected"] for row in results),
            "correctReviews": sum(row[mode] == REVIEW for row in reviews),
        }
    return {
        "total": len(results),
        "requiredReviews": len(reviews),
        "methods": methods,
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=PROJECT / "data/policy-boundaries.json",
                        help="Labeled snapshots to compare (default: policy boundary cases)")
    parser.add_argument("--case", dest="case_id", help="Show the input and both decisions for one case")
    args = parser.parse_args()
    try:
        cases = load_cases(args.cases)
        if args.case_id is None:
            output = compare(cases)
        else:
            if args.case_id not in cases:
                raise ValueError(f"Unknown case ID: {args.case_id}")
            case = cases[args.case_id]
            output = {**compare_case(case), "snapshot": case["snapshot"]}
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Policy comparison failed: {error}\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
