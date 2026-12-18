from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BenchmarkDatasetTests(unittest.TestCase):
    def test_at_least_twenty_questions(self) -> None:
        cases = json.loads((ROOT / "tests" / "benchmark_questions.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(cases), 20)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))

    def test_annotations_have_sql_and_expected_result(self) -> None:
        cases = json.loads((ROOT / "tests" / "benchmark_annotated.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 20)
        for case in cases:
            self.assertTrue(case["reference_sql"].startswith(("SELECT", "WITH")))
            self.assertTrue(case["expected_columns"])
            self.assertTrue(case["expected_first_row"])
            self.assertGreaterEqual(case["expected_row_count"], 1)


if __name__ == "__main__":
    unittest.main()

