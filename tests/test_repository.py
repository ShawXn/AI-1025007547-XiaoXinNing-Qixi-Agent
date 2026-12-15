from __future__ import annotations

import sqlite3
import unittest
from pathlib import Path

from agent.repository import BusinessRepository


ROOT = Path(__file__).resolve().parents[1]


class RepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = BusinessRepository(ROOT / "data" / "business.db")

    def test_query_only_pragma(self) -> None:
        connection = self.repository.connect()
        try:
            value = connection.execute("PRAGMA query_only").fetchone()[0]
            self.assertEqual(value, 1)
        finally:
            connection.close()

    def test_write_is_rejected(self) -> None:
        connection = self.repository.connect()
        try:
            with self.assertRaises(sqlite3.OperationalError):
                connection.execute("DELETE FROM orders")
        finally:
            connection.close()

    def test_table_counts(self) -> None:
        counts = self.repository.table_counts()
        self.assertEqual(counts["orders"], 2448)
        self.assertEqual(counts["order_items"], 4855)
        self.assertEqual(counts["customers"], 360)
        self.assertEqual(counts["products"], 12)
        self.assertEqual(counts["inventory_snapshots"], 432)

    def test_dictionary_has_required_contract(self) -> None:
        dictionary = self.repository.data_dictionary()
        table_names = {table["name"] for table in dictionary["tables"]}
        self.assertEqual(table_names, set(BusinessRepository.TABLE_NAMES))
        self.assertIn("毛利率", dictionary["metrics"])
        self.assertIn("复购率", dictionary["metrics"])
        self.assertEqual(dictionary["time_window"]["end"], "2026-06-30")
        self.assertIn("query_only=ON", dictionary["access"])

    def test_overview_kpis(self) -> None:
        overview = self.repository.overview()
        self.assertEqual(overview["period"]["label"], "2026年Q2")
        self.assertAlmostEqual(overview["kpis"]["revenue"], 377411.0, places=2)
        self.assertAlmostEqual(overview["kpis"]["gross_margin"], 47.9, places=2)
        self.assertEqual(overview["kpis"]["active_customers"], 264)
        self.assertEqual(overview["kpis"]["risk_skus"], 3)
        self.assertGreater(overview["kpis"]["revenue_growth"], 0)

    def test_customer_sample_is_masked(self) -> None:
        rows = self.repository.query(
            "SELECT customer_name_masked FROM customers ORDER BY customer_id LIMIT 3"
        )
        self.assertEqual(
            [row["customer_name_masked"] for row in rows],
            ["客户0001", "客户0002", "客户0003"],
        )


if __name__ == "__main__":
    unittest.main()

