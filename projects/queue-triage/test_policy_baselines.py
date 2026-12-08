import json
import unittest

from policy_baselines import MEASUREMENTS, PROJECT, REVIEW, apply_runbook, compare, depth_only, load_cases


class PolicyBaselineChecks(unittest.TestCase):
    def test_published_comparison_matches_the_labeled_boundary_cases(self):
        cases = load_cases(PROJECT / "data/policy-boundaries.json")
        report = compare(cases)
        published = json.loads((PROJECT / "results/policy-comparison.json").read_text(encoding="utf-8"))
        self.assertEqual(report, published)
        self.assertEqual((report["total"], report["requiredReviews"]), (20, 7))
        self.assertEqual(report["methods"]["rules"], {"correct": 20, "correctReviews": 7})
        self.assertEqual(report["methods"]["depth"], {"correct": 7, "correctReviews": 2})

    def test_original_workload_reproduces_the_reference_baselines(self):
        report = compare(load_cases(PROJECT / "data/cases.json"))
        self.assertEqual((report["total"], report["requiredReviews"]), (12, 2))
        self.assertEqual(report["methods"]["rules"], {"correct": 12, "correctReviews": 2})
        self.assertEqual(report["methods"]["depth"], {"correct": 4, "correctReviews": 0})

    def test_boundary_inputs_are_distinct_from_the_original_workload(self):
        original = load_cases(PROJECT / "data/cases.json")
        boundary = load_cases(PROJECT / "data/policy-boundaries.json")
        self.assertTrue(original.keys().isdisjoint(boundary))
        snapshots = [json.dumps(case["snapshot"], sort_keys=True) for case in original.values()]
        for case in boundary.values():
            fingerprint = json.dumps(case["snapshot"], sort_keys=True)
            self.assertNotIn(fingerprint, snapshots, case["id"])
            snapshots.append(fingerprint)

    def test_missing_and_invalid_measurements_take_precedence_over_queue_signals(self):
        active = {"ready": 100, "consumers": 0, "newDeadLetters": 1,
                  "oldestReadySeconds": 300, "sampleAgeSeconds": 120}
        for field in MEASUREMENTS:
            missing = active.copy()
            del missing[field]
            with self.subTest(field=field, state="missing"):
                self.assertEqual(apply_runbook(missing), REVIEW)
            for value in (None, -1, True, 1.5, "1"):
                with self.subTest(field=field, value=value):
                    self.assertEqual(apply_runbook({**active, field: value}), REVIEW)
        self.assertEqual(depth_only({"ready": True}), REVIEW)


if __name__ == "__main__":
    unittest.main()
