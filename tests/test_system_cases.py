from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SystemCaseDatasetTests(unittest.TestCase):
    def test_at_least_ten_cases_and_unique_ids(self) -> None:
        cases = json.loads((ROOT / "tests" / "system_cases.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(cases), 10)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))

    def test_required_categories_are_covered(self) -> None:
        cases = json.loads((ROOT / "tests" / "system_cases.json").read_text(encoding="utf-8"))
        types = {case["type"] for case in cases}
        self.assertIn("正常流程", types)
        self.assertIn("边界输入", types)
        self.assertIn("模糊指令", types)
        self.assertIn("多轮澄清", types)
        self.assertIn("对抗输入", types)
        self.assertIn("领域外输入", types)


if __name__ == "__main__":
    unittest.main()

