import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from retrieval import BM25, Dense, Hit, Passage, embed, load_passages
from runbook import Question, calibrate, select, summarize


class RetrievalChecks(unittest.TestCase):
    def setUp(self):
        self.passage = Passage("runbooks/broker.md#disk-alarm", "Broker", "Disk alarm", "Check disk space.")

    def test_no_overlapping_terms_cannot_produce_a_citation(self):
        hits = BM25([self.passage]).rank(["photovoltaic tariffs"])[0]
        self.assertIsNone(select(hits, 0))

    def test_duplicate_markdown_anchors_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "broker.md").write_text("# Broker\n## Disk\nOne.\n## Disk\nTwo.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unique citation"):
                load_passages(Path(directory))

    def test_abstention_changes_the_answer_but_not_raw_recall(self):
        cases = [Question("a", "Disk space?", self.passage.source), Question("b", "Price?", None)]
        rankings = [[Hit(self.passage, 2.0)], [Hit(self.passage, 1.0)]]
        cutoff = calibrate(cases, rankings)
        result = summarize(cases, rankings, cutoff)
        self.assertEqual((result["correct_citations"], result["correct_abstentions"]), (1, 1))
        rejected = summarize(cases, rankings, 3.0)
        self.assertEqual((rejected["recalled_at_3"], rejected["correct_citations"]), (1, 0))

    def test_dense_cosine_ranking_keeps_each_vector_with_its_source(self):
        other = Passage("runbooks/memory.md#memory", "Memory", "Memory", "Inspect resident memory.")
        documents = BytesIO(json.dumps({"embeddings": [[10.0, 5.0], [1.0, 0.0]]}).encode())
        query = BytesIO(json.dumps({"embeddings": [[2.0, 0.0]]}).encode())
        with patch("retrieval.urlopen", side_effect=[documents, query]):
            hits = Dense([other, self.passage], "test-model").rank(["Disk space?"])[0]
        self.assertEqual(hits[0].passage, self.passage)
        self.assertAlmostEqual(hits[0].score, 1.0)

    def test_incomplete_embedding_batch_is_not_paired_with_sources(self):
        response = BytesIO(json.dumps({"embeddings": [[1.0]]}).encode())
        with patch("retrieval.urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "input batch"):
                embed(["first section", "second section"], "test-model")


if __name__ == "__main__":
    unittest.main()
