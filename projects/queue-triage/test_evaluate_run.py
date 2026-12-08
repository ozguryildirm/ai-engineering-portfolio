import json
import unittest

from evaluate_run import PROJECT, evaluate


class RecordedRunChecks(unittest.TestCase):
    def setUp(self):
        self.labels = json.loads((PROJECT / "data/cases.json").read_text(encoding="utf-8"))
        self.archive = json.loads((PROJECT / "results/qwen3-4b.json").read_text(encoding="utf-8"))
        self.run = self.archive["defaultRun"]["evaluation"]

    def test_artifact_and_raw_run_produce_the_same_metrics(self):
        summary, cases = evaluate(self.archive, self.labels)
        self.assertEqual((summary, cases), evaluate(self.run, self.labels))
        self.assertEqual(summary["total"], 12)
        self.assertEqual(summary["latencyMs"]["observations"], 12)
        elapsed = sorted(row["elapsedMs"] for row in cases.values())
        self.assertEqual(summary["latencyMs"]["median"], round((elapsed[5] + elapsed[6]) / 2, 2))
        self.assertEqual(summary["latencyMs"]["p95NearestRank"], elapsed[-1])
        self.assertEqual(cases["stalled-small"]["status"], "timeout")

    def test_failure_fallback_does_not_earn_handoff_credit(self):
        summary, cases = evaluate(self.run, self.labels)
        self.assertEqual(cases["partial-snapshot"]["action"], cases["partial-snapshot"]["expected"])
        self.assertFalse(cases["partial-snapshot"]["correct"])
        self.assertTrue(cases["stale-sample"]["correct"])
        self.assertEqual((summary["requiredReviews"], summary["correctReviews"]), (2, 1))

    def test_duplicate_and_missing_cases_are_detected(self):
        self.run["results"].append(self.run["results"][0])
        with self.assertRaisesRegex(ValueError, "duplicate result ID"):
            evaluate(self.run, self.labels)
        self.run["results"] = self.run["results"][:-2]
        with self.assertRaisesRegex(ValueError, "Case IDs differ"):
            evaluate(self.run, self.labels)

    def test_stored_total_cannot_override_recomputed_errors(self):
        self.run["errors"] = 0
        with self.assertRaisesRegex(ValueError, "recomputed 9"):
            evaluate(self.run, self.labels)

    def test_trace_with_an_unknown_tool_is_rejected(self):
        row = next(item for item in self.run["results"] if item["id"] == "mixed-signals")
        row["decision"]["toolTrace"].append("write_queue_policy")
        with self.assertRaisesRegex(ValueError, "unrecognized tool"):
            evaluate(self.run, self.labels)

    def test_success_without_both_tools_is_rejected(self):
        row = next(item for item in self.run["results"] if item["id"] == "fresh-burst")
        row["decision"]["toolTrace"] = ["get_queue_snapshot"]
        with self.assertRaisesRegex(ValueError, "lacks required tool evidence"):
            evaluate(self.run, self.labels)


if __name__ == "__main__":
    unittest.main()
