from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from agent.analytics import attach_rows, build_for_plan, previous_window
from agent.planner import plan_question
from agent.repository import BusinessRepository
from agent.safety import validate_readonly_sql


ROOT = Path(__file__).resolve().parents[1]
BUSINESS_DATE = date(2026, 6, 30)


class AnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repository = BusinessRepository(ROOT / "data" / "business.db")

    def execute(self, question: str) -> tuple[object, list[dict]]:
        plan = plan_question(question, BUSINESS_DATE)
        result = build_for_plan(plan)
        safe, reason = validate_readonly_sql(result.sql)
        self.assertTrue(safe, reason)
        rows = self.repository.query(result.sql, result.params)
        attach_rows(result, rows)
        return result, rows

    def test_region_ranking_top_three(self) -> None:
        result, rows = self.execute("2026年Q2华东区销售额最高的3个品类")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["品类"], "数码配件")
        self.assertAlmostEqual(rows[0]["销售额"], 42411.54, places=2)
        self.assertEqual(result.chart["labels"], [row["品类"] for row in rows])

    def test_summary_by_region(self) -> None:
        _, rows = self.execute("2026年Q1华南区订单数")
        self.assertEqual(len(rows), 1)
        self.assertGreater(rows[0]["订单数"], 0)
        self.assertGreater(rows[0]["销售额"], 0)

    def test_monthly_trend_has_twelve_rows(self) -> None:
        result, rows = self.execute("2025年各月销售额趋势")
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0]["月份"], "2025-01")
        self.assertEqual(rows[-1]["月份"], "2025-12")
        self.assertEqual(len(result.chart["series"]), 2)

    def test_margin_decline_uses_previous_quarter(self) -> None:
        plan = plan_question("2026年Q1华东区各类产品毛利下滑最快", BUSINESS_DATE)
        previous = previous_window(plan)
        self.assertEqual(previous, ("2025-10-01", "2025-12-31"))
        _, rows = self.execute(plan.original_question)
        self.assertEqual(rows[0]["商品"], "便携标签机")
        self.assertAlmostEqual(rows[0]["毛利率变化pp"], -1.12, places=2)

    def test_inventory_risk(self) -> None:
        _, rows = self.execute("2026年Q2库存低于安全线且周转风险最高的产品")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["商品"], "坚果能量组合")
        self.assertLess(rows[0]["库存/补货点%"], 100)

    def test_customer_repurchase(self) -> None:
        _, rows = self.execute("2026年Q2复购率最高的客户层级")
        self.assertEqual(rows[0]["客户层级"], "银卡会员")
        self.assertAlmostEqual(rows[0]["复购率%"], 57.81, places=2)

    def test_product_filter_is_applied(self) -> None:
        _, rows = self.execute("2026年Q2降噪耳机 Lite的毛利率")
        self.assertEqual(len(rows), 1)
        self.assertGreater(rows[0]["销售额"], 0)
        self.assertGreater(rows[0]["毛利率%"], 0)

    def test_comparison_summary(self) -> None:
        result, rows = self.execute("2026年Q1西南区销售额与去年同比")
        self.assertEqual(len(rows), 1)
        self.assertIn("销售额变化%", rows[0])
        self.assertEqual(result.chart["type"], "comparison")
        self.assertEqual(len(result.chart["series"][0]["values"]), 2)

    def test_clarification_plan_cannot_build_sql(self) -> None:
        plan = plan_question("哪类产品毛利下滑最快？", BUSINESS_DATE)
        with self.assertRaises(ValueError):
            build_for_plan(plan)

    def test_channel_query(self) -> None:
        _, rows = self.execute("2026年Q2各渠道销售额和毛利率")
        self.assertEqual(len(rows), 3)
        self.assertEqual(set(rows[0]), {"渠道", "毛利率", "销售额", "订单数"})


if __name__ == "__main__":
    unittest.main()

