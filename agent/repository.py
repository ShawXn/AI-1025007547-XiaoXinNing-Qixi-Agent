from __future__ import annotations

import calendar
import sqlite3
from pathlib import Path
from typing import Any


class BusinessRepository:
    """Read-only access to the anonymized business dataset."""

    TABLE_NAMES = (
        "regions",
        "categories",
        "channels",
        "products",
        "customers",
        "orders",
        "order_items",
        "inventory_snapshots",
    )

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        if not self.db_path.exists():
            raise FileNotFoundError(f"数据库不存在: {self.db_path}")

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            f"file:{self.db_path.as_posix()}?mode=ro",
            uri=True,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA busy_timeout = 3000")
        return connection

    def query(
        self,
        sql: str,
        params: tuple[Any, ...] | list[Any] = (),
    ) -> list[dict[str, Any]]:
        connection = self.connect()
        try:
            rows = connection.execute(sql, params).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def scalar(
        self,
        sql: str,
        params: tuple[Any, ...] | list[Any] = (),
    ) -> Any:
        rows = self.query(sql, params)
        if not rows:
            return None
        return next(iter(rows[0].values()))

    def max_order_date(self) -> str:
        value = self.scalar("SELECT MAX(order_date) FROM orders")
        return str(value)

    def table_counts(self) -> dict[str, int]:
        counts = {}
        for table in self.TABLE_NAMES:
            value = self.scalar(f"SELECT COUNT(*) FROM {table}")
            counts[table] = int(value or 0)
        return counts

    def overview(self) -> dict[str, Any]:
        max_date = self.max_order_date()
        year, month = int(max_date[:4]), int(max_date[5:7])
        quarter = (month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        start = f"{year:04d}-{start_month:02d}-01"
        period = self.query(
            """
            SELECT
                ROUND(SUM(oi.gross_revenue), 2) AS revenue,
                ROUND(SUM(oi.gross_profit) / NULLIF(SUM(oi.gross_revenue), 0) * 100, 2)
                    AS gross_margin,
                COUNT(DISTINCT o.customer_id) AS active_customers
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.order_id
            WHERE o.order_date BETWEEN ? AND ?
            """,
            (start, max_date),
        )[0]
        risk = self.scalar(
            """
            WITH latest AS (
                SELECT MAX(snapshot_date) AS snapshot_date
                FROM inventory_snapshots
                WHERE snapshot_date <= ?
            ),
            stock AS (
                SELECT
                    i.product_id,
                    SUM(i.stock_qty) AS stock_qty,
                    SUM(i.reorder_point) AS reorder_point
                FROM inventory_snapshots i
                JOIN latest l ON l.snapshot_date = i.snapshot_date
                GROUP BY i.product_id
            )
            SELECT COUNT(*)
            FROM stock
            WHERE stock_qty < reorder_point
            """,
            (max_date,),
        )

        if quarter == 1:
            previous_start = f"{year - 1:04d}-10-01"
            previous_end = f"{year - 1:04d}-12-31"
        else:
            previous_start_month = start_month - 3
            previous_end_month = start_month - 1
            previous_start = f"{year:04d}-{previous_start_month:02d}-01"
            previous_end = (
                f"{year:04d}-{previous_end_month:02d}-"
                f"{calendar.monthrange(year, previous_end_month)[1]:02d}"
            )
        previous_revenue = self.scalar(
            """
            SELECT ROUND(SUM(gross_revenue), 2)
            FROM orders JOIN order_items USING(order_id)
            WHERE order_date BETWEEN ? AND ?
            """,
            (previous_start, previous_end),
        ) or 0
        growth = None
        if previous_revenue:
            growth = round(
                (period["revenue"] - previous_revenue) / previous_revenue * 100,
                2,
            )
        return {
            "period": {
                "start": start,
                "end": max_date,
                "label": f"{year}年Q{quarter}",
            },
            "kpis": {
                "revenue": period["revenue"] or 0,
                "gross_margin": period["gross_margin"] or 0,
                "active_customers": period["active_customers"] or 0,
                "risk_skus": int(risk or 0),
                "revenue_growth": growth,
            },
            "data_status": {
                "mode": "只读演示库",
                "synthetic": True,
                "privacy": "客户字段已掩码",
                "last_date": max_date,
            },
        }

    def data_dictionary(self) -> dict[str, Any]:
        return {
            "database": "SMART_RETAIL",
            "access": "SQLite URI mode=ro + PRAGMA query_only=ON",
            "time_window": {
                "start": "2025-01-01",
                "end": self.max_order_date(),
            },
            "tables": [
                {
                    "name": "regions",
                    "label": "区域维表",
                    "grain": "一行一个区域",
                    "fields": ["region_id", "region_name"],
                },
                {
                    "name": "categories",
                    "label": "品类维表",
                    "grain": "一行一个商品品类",
                    "fields": ["category_id", "category_name"],
                },
                {
                    "name": "channels",
                    "label": "渠道维表",
                    "grain": "一行一个销售渠道",
                    "fields": ["channel_id", "channel_name"],
                },
                {
                    "name": "products",
                    "label": "商品维表",
                    "grain": "一行一个SKU",
                    "fields": [
                        "product_id",
                        "sku",
                        "product_name",
                        "category_id",
                        "unit_cost",
                        "list_price",
                    ],
                },
                {
                    "name": "customers",
                    "label": "脱敏客户维表",
                    "grain": "一行一个脱敏客户",
                    "fields": [
                        "customer_id",
                        "customer_code",
                        "customer_name_masked",
                        "customer_tier",
                        "city",
                        "region_id",
                        "join_date",
                    ],
                },
                {
                    "name": "orders",
                    "label": "订单主表",
                    "grain": "一行一个订单",
                    "fields": [
                        "order_id",
                        "order_no",
                        "order_date",
                        "customer_id",
                        "region_id",
                        "channel_id",
                    ],
                },
                {
                    "name": "order_items",
                    "label": "订单明细",
                    "grain": "一行一个订单商品",
                    "fields": [
                        "order_item_id",
                        "order_id",
                        "product_id",
                        "quantity",
                        "unit_price",
                        "discount_rate",
                        "unit_cost",
                        "gross_revenue",
                        "gross_profit",
                    ],
                },
                {
                    "name": "inventory_snapshots",
                    "label": "库存快照",
                    "grain": "一行一个日期×商品×仓库",
                    "fields": [
                        "snapshot_date",
                        "product_id",
                        "warehouse",
                        "stock_qty",
                        "reorder_point",
                        "in_transit_qty",
                    ],
                },
            ],
            "relationships": [
                "products.category_id -> categories.category_id",
                "customers.region_id -> regions.region_id",
                "orders.customer_id -> customers.customer_id",
                "orders.region_id -> regions.region_id",
                "orders.channel_id -> channels.channel_id",
                "order_items.order_id -> orders.order_id",
                "order_items.product_id -> products.product_id",
                "inventory_snapshots.product_id -> products.product_id",
            ],
            "metrics": {
                "销售额": "SUM(gross_revenue)，按订单明细实收金额汇总",
                "毛利额": "SUM(gross_profit)，销售额减商品成本",
                "毛利率": "毛利额 / 销售额 × 100%",
                "订单数": "COUNT(DISTINCT order_id)",
                "销量": "SUM(quantity)",
                "客单价": "销售额 / 订单数",
                "复购率": "期内订单数大于1的客户数 / 活跃客户数",
                "库存风险": "最新快照库存低于补货点，或库存覆盖天数不足14天",
            },
        }

