"""Reproduce the published summaries from the retained per-pair records."""

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiment" / "scripts"))

from aggregate_pairs import aggregate, load_pairs
from artifact_integrity import verify_sealed_artifact
from summarize_artifact_details import summarize


class RetainedResultsTests(unittest.TestCase):
    def setUp(self):
        self.results = ROOT / "results" / "confirmatory"

    def read(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def test_aggregate_matches_all_retained_pairs(self):
        pairs = load_pairs(self.results / "pairs")
        self.assertEqual(len(pairs), 20)
        self.assertEqual(
            aggregate(pairs, 20),
            self.read(self.results / "aggregate" / "report.json"),
        )

    def test_detailed_summary_matches_original_condition_records(self):
        self.assertEqual(
            summarize(self.results / "pairs", "confirmatory"),
            self.read(self.results / "detailed" / "report.json"),
        )

    def test_retained_typed_deltas_keep_their_original_content_versions(self):
        paths = sorted((self.results / "pairs").glob(
            "confirmatory/pair-*/*/model/typed-delta.json"
        ))
        self.assertEqual(len(paths), 40)
        for path in paths:
            with self.subTest(path=path.relative_to(self.results)):
                verify_sealed_artifact(
                    self.read(path), "deltaVersion", "emac.candidate-model-delta/v4"
                )


if __name__ == "__main__":
    unittest.main()
