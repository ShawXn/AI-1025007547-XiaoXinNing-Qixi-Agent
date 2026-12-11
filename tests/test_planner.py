from __future__ import annotations

import unittest
from datetime import date

from agent.planner import (
    QueryPlan,
    parse_time_window,
    plan_question,
    quarter_bounds,
)


BUSINESS_DATE = date(2026, 6, 30)


class TimeWindowTests(unittest.TestCase):
    def test_explicit_quarter(self) -> None:
        start, end, label, explicit = parse_time_window("2026年Q2销售额", BUSINESS_DATE)
        self.assertEqual((start, end, label, explicit), (
            "2026-04-01",
            "2026-06-30",
            "2026年Q2",
            True,
        ))

    def test_historical_quarter_not_replaced_by_current_year(self) -> None:
        start, end, label, _ = parse_time_window("2025Q4销售额", BUSINESS_DATE)
        self.assertEqual((start, end, label), (
            "2025-10-01",
            "2025-12-31",
            "2025年Q4",
        ))

    def test_chinese_quarter(self) -> None:
        start, end, label, _ = parse_time_window("2026年第三季度", BUSINESS_DATE)
        self.assertEqual((start, end, label), (
            "2026-07-01",
            "2026-09-30",
            "2026年Q3",
        ))

    def test_previous_quarter(self) -> None:
        start, end, label, _ = parse_time_window("上季度", BUSINESS_DATE)
        self.assertEqual((start, end, label), (
            "2026-01-01",
            "2026-03-31",
            "2026年Q1",
        ))

    def test_previous_month(self) -> None:
        start, end, label, _ = parse_time_window("上个月", BUSINESS_DATE)
        self.assertEqual((start, end, label), (
            "2026-05-01",
            "2026-05-31",
            "2026年5月",
        ))

    def test_explicit_date_range(self) -> None:
        start, end, label, _ = parse_time_window(
            "2026-01-15至2026-02-10",
            BUSINESS_DATE,
        )
        self.assertEqual((start, end, label), (
            "2026-01-15",
            "2026-02-10",
            "2026-01-15 至 2026-02-10",
        ))

    def test_invalid_quarter_rejected(self) -> None:
        with self.assertRaises(ValueError):
            quarter_bounds(2026, 5)


class QueryPlanTests(unittest.TestCase):
    def test_ranking_slots(self) -> None:
        plan = plan_question("2026年Q2华东区销售额最高的3个品类", BUSINESS_DATE)
        self.assertEqual(plan.intent, "ranking")
        self.assertEqual(plan.dimension, "categories")
        self.assertEqual(plan.metric, "revenue")
        self.assertEqual(plan.filters["region"], "华东")
        self.assertEqual(plan.top_n, 3)
        self.assertFalse(plan.needs_clarification)

    def test_channel_dimension(self) -> None:
        plan = plan_question("2026年Q2各渠道销售额和毛利率", BUSINESS_DATE)
        self.assertEqual(plan.dimension, "channels")
        self.assertEqual(plan.metric, "gross_margin")

    def test_customer_dimension_and_metric(self) -> None:
        plan = plan_question("2026年Q2复购率最高的客户层级", BUSINESS_DATE)
        self.assertEqual(plan.intent, "customer")
        self.assertEqual(plan.dimension, "customer_tier")
        self.assertEqual(plan.metric, "repurchase_rate")

    def test_inventory_dimension(self) -> None:
        plan = plan_question("2026年Q2库存风险最高的产品", BUSINESS_DATE)
        self.assertEqual(plan.intent, "inventory")
        self.assertEqual(plan.dimension, "products")

    def test_trend_dimension(self) -> None:
        plan = plan_question("2025年各月销售额趋势", BUSINESS_DATE)
        self.assertEqual(plan.intent, "trend")
        self.assertEqual(plan.dimension, "months")
        self.assertEqual(plan.time_label, "2025年")

    def test_product_filter(self) -> None:
        plan = plan_question("2026年Q2降噪耳机 Lite的毛利率", BUSINESS_DATE)
        self.assertEqual(plan.filters["product_name"], "降噪耳机 Lite")
        self.assertEqual(plan.metric, "gross_margin")

    def test_margin_decline_without_time_requests_clarification(self) -> None:
        plan = plan_question("哪类产品毛利下滑最快？", BUSINESS_DATE)
        self.assertTrue(plan.needs_clarification)
        self.assertEqual(plan.missing_slots, ["time_window"])
        self.assertIn("请确认分析期间", plan.clarifying_question)

    def test_margin_decline_with_time_executes_plan(self) -> None:
        plan = plan_question("2026年Q1华东区各类产品毛利下滑最快", BUSINESS_DATE)
        self.assertFalse(plan.needs_clarification)
        self.assertEqual(plan.filters["region"], "华东")

    def test_compare_mode_yoy(self) -> None:
        plan = plan_question("2026年Q1西南区销售额与去年同比", BUSINESS_DATE)
        self.assertEqual(plan.compare_mode, "yoy")

    def test_query_plan_serialization_round_trip(self) -> None:
        plan = plan_question("2026年Q1全国毛利率", BUSINESS_DATE)
        restored = QueryPlan.from_dict(plan.to_dict())
        self.assertEqual(restored.to_dict(), plan.to_dict())


if __name__ == "__main__":
    unittest.main()

