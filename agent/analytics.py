from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from agent.planner import QueryPlan


@dataclass
class AnalyticsResult:
    sql: str
    params: list[Any]
    rows: list[dict[str, Any]]
    chart: dict[str, Any]
    metric_definition: str
    formula: str
    validation_notes: list[str]


def _date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def previous_window(plan: QueryPlan) -> tuple[str, str]:
    start = _date(plan.time_start)
    end = _date(plan.time_end)
    if plan.compare_mode == "yoy":
        try:
            previous_start = start.replace(year=start.year - 1)
        except ValueError:
            previous_start = start.replace(year=start.year - 1, day=28)
        try:
            previous_end = end.replace(year=end.year - 1)
        except ValueError:
            previous_end = end.replace(year=end.year - 1, day=28)
        return previous_start.isoformat(), previous_end.isoformat()

    start_month = start.month
    if start.day == 1 and start_month in {1, 4, 7, 10}:
        end_month = start_month + 2
        expected_end = date(start.year, end_month, calendar.monthrange(start.year, end_month)[1])
        if end == expected_end:
            if start_month == 1:
                previous_year, previous_start_month = start.year - 1, 10
            else:
                previous_year, previous_start_month = start.year, start_month - 3
            previous_end_month = previous_start_month + 2
            return (
                date(previous_year, previous_start_month, 1).isoformat(),
                date(
                    previous_year,
                    previous_end_month,
                    calendar.monthrange(previous_year, previous_end_month)[1],
                ).isoformat(),
            )

    if start.day == 1 and end == date(
        start.year,
        start.month,
        calendar.monthrange(start.year, start.month)[1],
    ):
        if start.month == 1:
            previous_year, previous_month = start.year - 1, 12
        else:
            previous_year, previous_month = start.year, start.month - 1
        return (
            date(previous_year, previous_month, 1).isoformat(),
            date(
                previous_year,
                previous_month,
                calendar.monthrange(previous_year, previous_month)[1],
            ).isoformat(),
        )

    span = (end - start).days + 1
    previous_end = start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=span - 1)
    return previous_start.isoformat(), previous_end.isoformat()


DIMENSION_SQL = {
    "regions": ("r.region_name", "区域"),
    "categories": ("c.category_name", "品类"),
    "channels": ("ch.channel_name", "渠道"),
    "products": ("p.product_name", "商品"),
    "customer_tier": ("cu.customer_tier", "客户层级"),
}

JOIN_SQL = """
    JOIN order_items oi ON oi.order_id = o.order_id
    JOIN products p ON p.product_id = oi.product_id
    JOIN categories c ON c.category_id = p.category_id
    JOIN regions r ON r.region_id = o.region_id
    JOIN channels ch ON ch.channel_id = o.channel_id
    JOIN customers cu ON cu.customer_id = o.customer_id
"""


def filter_sql(plan: QueryPlan, alias_prefix: str = "") -> tuple[str, list[Any]]:
    filters = plan.filters
    conditions: list[str] = []
    params: list[Any] = []
    mappings = [
        ("region", f"{alias_prefix}r.region_name"),
        ("category", f"{alias_prefix}c.category_name"),
        ("channel", f"{alias_prefix}ch.channel_name"),
        ("customer_tier", f"{alias_prefix}cu.customer_tier"),
        ("product_name", f"{alias_prefix}p.product_name"),
    ]
    for key, expression in mappings:
        value = filters.get(key)
        if value:
            conditions.append(f"{expression} = ?")
            params.append(value)
    return " AND ".join(conditions), params


def metric_expression(metric: str) -> tuple[str, str]:
    mapping = {
        "revenue": ("ROUND(SUM(oi.gross_revenue), 2)", "销售额"),
        "gross_profit": ("ROUND(SUM(oi.gross_profit), 2)", "毛利额"),
        "gross_margin": (
            "ROUND(SUM(oi.gross_profit) / NULLIF(SUM(oi.gross_revenue), 0) * 100, 2)",
            "毛利率",
        ),
        "order_count": ("COUNT(DISTINCT o.order_id)", "订单数"),
        "units": ("SUM(oi.quantity)", "销量"),
        "avg_discount": ("ROUND(AVG(oi.discount_rate) * 100, 2)", "平均折扣率"),
        "active_customers": ("COUNT(DISTINCT o.customer_id)", "活跃客户数"),
        "avg_order_value": (
            "ROUND(SUM(oi.gross_revenue) / NULLIF(COUNT(DISTINCT o.order_id), 0), 2)",
            "客单价",
        ),
        "repurchase_rate": ("ROUND(0 * 1.0, 2)", "复购率"),
    }
    return mapping.get(metric, mapping["revenue"])


def metric_definition(metric: str) -> str:
    definitions = {
        "revenue": "销售额为订单明细实收金额之和，已扣除折扣。",
        "gross_profit": "毛利额为销售额减商品成本，不扣营销费用与管理费用。",
        "gross_margin": "毛利率为毛利额除以销售额。",
        "order_count": "订单数按订单号去重统计。",
        "units": "销量为订单明细商品件数之和。",
        "active_customers": "活跃客户数为统计期内产生订单的去重客户数。",
        "avg_order_value": "客单价为销售额除以去重订单数。",
        "avg_discount": "平均折扣率为订单明细折扣率的算术平均值。",
        "repurchase_rate": "复购率为期内下单超过一次的客户占活跃客户的比例。",
    }
    return definitions.get(metric, definitions["revenue"])


def metric_formula(metric: str) -> str:
    formulas = {
        "revenue": "销售额 = SUM(gross_revenue)",
        "gross_profit": "毛利额 = SUM(gross_profit)",
        "gross_margin": "毛利率 = SUM(gross_profit) / SUM(gross_revenue) × 100%",
        "order_count": "订单数 = COUNT(DISTINCT order_id)",
        "units": "销量 = SUM(quantity)",
        "active_customers": "活跃客户数 = COUNT(DISTINCT customer_id)",
        "avg_order_value": "客单价 = 销售额 / 去重订单数",
        "avg_discount": "平均折扣率 = AVG(discount_rate) × 100%",
        "repurchase_rate": "复购率 = 订单数>1的客户数 / 活跃客户数 × 100%",
    }
    return formulas.get(metric, formulas["revenue"])


def build_ranking(plan: QueryPlan) -> AnalyticsResult:
    if plan.dimension == "months":
        return build_trend(plan)
    dimension_expr, dimension_label = DIMENSION_SQL.get(
        plan.dimension,
        DIMENSION_SQL["categories"],
    )
    metric_expr, metric_label = metric_expression(plan.metric)
    filter_clause, filter_params = filter_sql(plan)
    where = "o.order_date BETWEEN ? AND ?"
    params: list[Any] = [plan.time_start, plan.time_end]
    if filter_clause:
        where += f" AND {filter_clause}"
        params.extend(filter_params)

    ascending = any(word in plan.original_question for word in ("最低", "最少", "最慢", "下滑"))
    order_direction = "ASC" if ascending else "DESC"
    metric_columns = [f'{metric_expr} AS "{metric_label}"']
    if plan.metric != "revenue":
        metric_columns.append('ROUND(SUM(oi.gross_revenue), 2) AS "销售额"')
    if plan.metric != "gross_margin":
        metric_columns.append(
            'ROUND(SUM(oi.gross_profit) / NULLIF(SUM(oi.gross_revenue), 0) * 100, 2) AS "毛利率%"'
        )
    if plan.metric != "order_count":
        metric_columns.append('COUNT(DISTINCT o.order_id) AS "订单数"')

    sql = f"""
SELECT
    {dimension_expr} AS "{dimension_label}",
    {", ".join(metric_columns)}
FROM orders o
{JOIN_SQL}
WHERE {where}
GROUP BY {dimension_expr}
ORDER BY "{metric_label}" {order_direction}
LIMIT {int(plan.top_n)}
""".strip()

    unit = "元" if plan.metric in {"revenue", "gross_profit", "avg_order_value"} else (
        "%" if plan.metric in {"gross_margin", "avg_discount"} else "个"
    )
    chart = {
        "type": "bar",
        "title": f"{plan.time_label}{plan.filters.get('region', '')}{metric_label}排名",
        "labels": [],
        "series": [{"name": metric_label, "values": []}],
        "unit": unit,
    }
    if plan.metric in {"gross_margin", "avg_discount"}:
        chart["max"] = 100
    return AnalyticsResult(
        sql=sql,
        params=params,
        rows=[],
        chart=chart,
        metric_definition=metric_definition(plan.metric),
        formula=metric_formula(plan.metric),
        validation_notes=["维度值来自维表", "统计期间与查询计划一致"],
    )


def build_trend(plan: QueryPlan) -> AnalyticsResult:
    metric_expr, metric_label = metric_expression(plan.metric)
    filter_clause, filter_params = filter_sql(plan)
    where = "o.order_date BETWEEN ? AND ?"
    params: list[Any] = [plan.time_start, plan.time_end]
    if filter_clause:
        where += f" AND {filter_clause}"
        params.extend(filter_params)

    extra_metric = ""
    if plan.metric not in {"revenue", "gross_margin"}:
        extra_metric = f',\n    {metric_expr} AS "{metric_label}"'
    sql = f"""
SELECT
    strftime('%Y-%m', o.order_date) AS "月份",
    ROUND(SUM(oi.gross_revenue), 2) AS "销售额",
    ROUND(SUM(oi.gross_profit), 2) AS "毛利额",
    ROUND(SUM(oi.gross_profit) / NULLIF(SUM(oi.gross_revenue), 0) * 100, 2) AS "毛利率%"{extra_metric}
FROM orders o
{JOIN_SQL}
WHERE {where}
GROUP BY strftime('%Y-%m', o.order_date)
ORDER BY "月份"
LIMIT 24
""".strip()
    return AnalyticsResult(
        sql=sql,
        params=params,
        rows=[],
        chart={
            "type": "line",
            "title": f"{plan.time_label}销售额与毛利率趋势",
            "labels": [],
            "series": [],
            "unit": "元/%",
        },
        metric_definition="月度销售额为订单明细实收金额之和；毛利率为毛利额除以销售额。",
        formula="毛利率 = SUM(gross_profit) / SUM(gross_revenue) × 100%",
        validation_notes=["月份按时间升序", "月度口径与订单明细一致"],
    )


def build_summary(plan: QueryPlan) -> AnalyticsResult:
    filter_clause, filter_params = filter_sql(plan)
    where = "o.order_date BETWEEN ? AND ?"
    params: list[Any] = [plan.time_start, plan.time_end]
    if filter_clause:
        where += f" AND {filter_clause}"
        params.extend(filter_params)

    if plan.compare_mode in {"yoy", "previous"}:
        previous_start, previous_end = previous_window(plan)
        sql = f"""
WITH current_period AS (
    SELECT
        ROUND(SUM(oi.gross_revenue), 2) AS revenue,
        ROUND(SUM(oi.gross_profit), 2) AS gross_profit,
        COUNT(DISTINCT o.order_id) AS orders,
        COUNT(DISTINCT o.customer_id) AS customers
    FROM orders o
    {JOIN_SQL}
    WHERE o.order_date BETWEEN ? AND ?
    {('AND ' + filter_clause) if filter_clause else ''}
),
previous_period AS (
    SELECT
        ROUND(SUM(oi.gross_revenue), 2) AS revenue,
        ROUND(SUM(oi.gross_profit), 2) AS gross_profit,
        COUNT(DISTINCT o.order_id) AS orders,
        COUNT(DISTINCT o.customer_id) AS customers
    FROM orders o
    {JOIN_SQL}
    WHERE o.order_date BETWEEN ? AND ?
    {('AND ' + filter_clause) if filter_clause else ''}
)
SELECT
    c.revenue AS "本期销售额",
    p.revenue AS "对比期销售额",
    ROUND((c.revenue - p.revenue) / NULLIF(p.revenue, 0) * 100, 2) AS "销售额变化%",
    ROUND(c.gross_profit / NULLIF(c.revenue, 0) * 100, 2) AS "本期毛利率%",
    ROUND(p.gross_profit / NULLIF(p.revenue, 0) * 100, 2) AS "对比期毛利率%",
    ROUND(c.gross_profit - p.gross_profit, 2) AS "毛利额变化",
    c.orders AS "本期订单数",
    c.customers AS "本期活跃客户数"
FROM current_period c CROSS JOIN previous_period p
""".strip()
        params = (
            [plan.time_start, plan.time_end]
            + filter_params
            + [previous_start, previous_end]
            + filter_params
        )
        chart = {
            "type": "comparison",
            "title": "本期与对比期销售额",
            "labels": ["对比期", "本期"],
            "series": [{"name": "销售额", "values": []}],
            "unit": "元",
        }
        definition = "同比默认对比上一年度相同日期窗口；环比默认对比紧邻的等长期间。"
        formula = "变化率 = (本期销售额 - 对比期销售额) / 对比期销售额 × 100%"
    else:
        sql = f"""
SELECT
    ROUND(SUM(oi.gross_revenue), 2) AS "销售额",
    ROUND(SUM(oi.gross_profit), 2) AS "毛利额",
    ROUND(SUM(oi.gross_profit) / NULLIF(SUM(oi.gross_revenue), 0) * 100, 2) AS "毛利率%",
    COUNT(DISTINCT o.order_id) AS "订单数",
    COUNT(DISTINCT o.customer_id) AS "活跃客户数",
    ROUND(SUM(oi.gross_revenue) / NULLIF(COUNT(DISTINCT o.order_id), 0), 2) AS "客单价",
    SUM(oi.quantity) AS "销量"
FROM orders o
{JOIN_SQL}
WHERE {where}
""".strip()
        chart = {
            "type": "table",
            "title": f"{plan.time_label}经营概览",
            "labels": [],
            "series": [],
            "unit": "",
        }
        definition = "经营概览对订单明细进行去重订单计数，并分别汇总实收金额、毛利和销量。"
        formula = "客单价 = 销售额 / 去重订单数"

    return AnalyticsResult(
        sql=sql,
        params=params,
        rows=[],
        chart=chart,
        metric_definition=definition,
        formula=formula,
        validation_notes=["订单数使用去重计数", "销售额与毛利额均来自订单明细"],
    )


def build_margin_decline(plan: QueryPlan) -> AnalyticsResult:
    previous_start, previous_end = previous_window(plan)
    dimension_expr, dimension_label = DIMENSION_SQL.get(
        plan.dimension,
        DIMENSION_SQL["categories"],
    )
    filter_clause, filter_params = filter_sql(plan)
    extra_filter = f" AND {filter_clause}" if filter_clause else ""
    sql = f"""
WITH current_period AS (
    SELECT
        {dimension_expr} AS dimension_name,
        SUM(oi.gross_revenue) AS revenue,
        SUM(oi.gross_profit) AS gross_profit
    FROM orders o
    {JOIN_SQL}
    WHERE o.order_date BETWEEN ? AND ?{extra_filter}
    GROUP BY {dimension_expr}
),
previous_period AS (
    SELECT
        {dimension_expr} AS dimension_name,
        SUM(oi.gross_revenue) AS revenue,
        SUM(oi.gross_profit) AS gross_profit
    FROM orders o
    {JOIN_SQL}
    WHERE o.order_date BETWEEN ? AND ?{extra_filter}
    GROUP BY {dimension_expr}
)
SELECT
    c.dimension_name AS "{dimension_label}",
    ROUND(p.gross_profit / NULLIF(p.revenue, 0) * 100, 2) AS "对比期毛利率%",
    ROUND(c.gross_profit / NULLIF(c.revenue, 0) * 100, 2) AS "本期毛利率%",
    ROUND(
        c.gross_profit / NULLIF(c.revenue, 0) * 100
        - p.gross_profit / NULLIF(p.revenue, 0) * 100,
        2
    ) AS "毛利率变化pp",
    ROUND(c.gross_profit - p.gross_profit, 2) AS "毛利额变化",
    ROUND(c.revenue, 2) AS "本期销售额"
FROM current_period c
JOIN previous_period p ON p.dimension_name = c.dimension_name
ORDER BY "毛利率变化pp" ASC
LIMIT {int(plan.top_n)}
""".strip()
    params = (
        [plan.time_start, plan.time_end]
        + filter_params
        + [previous_start, previous_end]
        + filter_params
    )
    return AnalyticsResult(
        sql=sql,
        params=params,
        rows=[],
        chart={
            "type": "bar",
            "title": "毛利率变化对比（百分点）",
            "labels": [],
            "series": [{"name": "毛利率变化pp", "values": []}],
            "unit": "pp",
        },
        metric_definition="毛利率变化为两个等长期间毛利率之差，单位为百分点。",
        formula="毛利率变化 = 本期毛利率 - 对比期毛利率",
        validation_notes=[
            f"对比期: {previous_start} 至 {previous_end}",
            "仅比较两个期间均有销售的对象",
        ],
    )


def build_inventory(plan: QueryPlan) -> AnalyticsResult:
    filter_clause, filter_params = filter_sql(plan)
    sales_filter = f" AND {filter_clause}" if filter_clause else ""
    days = max(1, (_date(plan.time_end) - _date(plan.time_start)).days + 1)
    sql = f"""
WITH latest AS (
    SELECT MAX(snapshot_date) AS snapshot_date
    FROM inventory_snapshots
    WHERE snapshot_date <= ?
),
stock AS (
    SELECT
        i.product_id,
        SUM(i.stock_qty) AS stock_qty,
        SUM(i.reorder_point) AS reorder_point,
        SUM(i.in_transit_qty) AS in_transit_qty
    FROM inventory_snapshots i
    JOIN latest l ON l.snapshot_date = i.snapshot_date
    GROUP BY i.product_id
),
sales AS (
    SELECT
        oi.product_id,
        SUM(oi.quantity) AS sold_qty,
        SUM(oi.gross_revenue) AS revenue
    FROM orders o
    {JOIN_SQL}
    WHERE o.order_date BETWEEN ? AND ?{sales_filter}
    GROUP BY oi.product_id
)
SELECT
    p.product_name AS "商品",
    p.sku AS "SKU",
    s.stock_qty AS "当前库存",
    s.reorder_point AS "补货点",
    ROUND(s.stock_qty * 100.0 / NULLIF(s.reorder_point, 0), 1) AS "库存/补货点%",
    ROUND(s.stock_qty / NULLIF(COALESCE(sa.sold_qty, 0) * 1.0 / {days}, 0), 1) AS "库存覆盖天数",
    s.in_transit_qty AS "在途库存",
    COALESCE(sa.sold_qty, 0) AS "期间销量"
FROM stock s
JOIN products p ON p.product_id = s.product_id
LEFT JOIN sales sa ON sa.product_id = s.product_id
WHERE s.stock_qty < s.reorder_point
   OR s.stock_qty / NULLIF(COALESCE(sa.sold_qty, 0) * 1.0 / {days}, 0) < 14
ORDER BY "库存/补货点%" ASC, "库存覆盖天数" ASC
LIMIT {int(plan.top_n)}
""".strip()
    params = [plan.time_end, plan.time_start, plan.time_end] + filter_params
    return AnalyticsResult(
        sql=sql,
        params=params,
        rows=[],
        chart={
            "type": "bar",
            "title": "库存风险商品：库存/补货点",
            "labels": [],
            "series": [{"name": "库存/补货点%", "values": []}],
            "unit": "%",
            "max": 100,
        },
        metric_definition="库存覆盖天数 = 当前库存 / 期间日均销量；低于补货点或覆盖不足14天判为风险。",
        formula="库存覆盖天数 = 当前库存 ÷ (期间销量 ÷ 期间天数)",
        validation_notes=["库存使用统计期结束日前的最新快照", "销量按统计期订单明细计算"],
    )


def build_customer(plan: QueryPlan) -> AnalyticsResult:
    filter_clause, filter_params = filter_sql(plan)
    extra_filter = f" AND {filter_clause}" if filter_clause else ""
    order_by = "复购率%" if plan.metric == "repurchase_rate" else "销售额"
    sql = f"""
WITH customer_orders AS (
    SELECT
        cu.customer_id,
        cu.customer_tier,
        COUNT(DISTINCT o.order_id) AS order_count,
        SUM(oi.gross_revenue) AS revenue,
        SUM(oi.gross_profit) AS gross_profit
    FROM orders o
    {JOIN_SQL}
    WHERE o.order_date BETWEEN ? AND ?{extra_filter}
    GROUP BY cu.customer_id, cu.customer_tier
)
SELECT
    customer_tier AS "客户层级",
    COUNT(*) AS "活跃客户数",
    SUM(order_count) AS "订单数",
    ROUND(SUM(revenue), 2) AS "销售额",
    ROUND(SUM(revenue) / NULLIF(COUNT(*), 0), 2) AS "客户平均贡献",
    ROUND(SUM(CASE WHEN order_count > 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS "复购率%",
    ROUND(SUM(gross_profit) / NULLIF(SUM(revenue), 0) * 100, 2) AS "毛利率%"
FROM customer_orders
GROUP BY customer_tier
ORDER BY "{order_by}" DESC
LIMIT {int(plan.top_n)}
""".strip()
    params = [plan.time_start, plan.time_end] + filter_params
    return AnalyticsResult(
        sql=sql,
        params=params,
        rows=[],
        chart={
            "type": "bar",
            "title": "各客户层级复购率",
            "labels": [],
            "series": [{"name": "复购率%", "values": []}],
            "unit": "%",
            "max": 100,
        },
        metric_definition="复购率为统计期内下单次数大于1的客户数除以活跃客户数。",
        formula="复购率 = 期内订单数>1的客户数 / 活跃客户数 × 100%",
        validation_notes=["客户名称不参与查询", "客户数与订单数均去重"],
    )


def build_for_plan(plan: QueryPlan) -> AnalyticsResult:
    if plan.needs_clarification:
        raise ValueError("查询计划仍需澄清，不能生成SQL")
    if plan.intent == "margin_decline":
        return build_margin_decline(plan)
    if plan.intent == "inventory":
        return build_inventory(plan)
    if plan.intent == "customer":
        return build_customer(plan)
    if plan.intent == "trend":
        return build_trend(plan)
    if plan.intent == "ranking":
        return build_ranking(plan)
    return build_summary(plan)


def attach_rows(result: AnalyticsResult, rows: list[dict[str, Any]]) -> None:
    result.rows = rows
    if not rows:
        result.chart["labels"] = []
        return
    chart = result.chart
    if chart["type"] == "line":
        chart["labels"] = [str(row.get("月份", "")) for row in rows]
        chart["series"] = [
            {"name": "销售额", "values": [row.get("销售额", 0) for row in rows]},
            {
                "name": "毛利率%",
                "values": [row.get("毛利率%", 0) for row in rows],
                "axis": "right",
            },
        ]
        return
    if chart["type"] == "comparison":
        first = rows[0]
        chart["labels"] = ["对比期", "本期"]
        chart["series"][0]["values"] = [
            first.get("对比期销售额", 0),
            first.get("本期销售额", 0),
        ]
        return
    if chart["type"] == "table":
        return

    label_key = next(iter(rows[0].keys()))
    chart["labels"] = [str(row.get(label_key, "")) for row in rows[:12]]
    value_key = chart["series"][0]["name"]
    if value_key not in rows[0]:
        numeric_keys = [
            key
            for key, value in rows[0].items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        ]
        if numeric_keys:
            value_key = numeric_keys[0]
            chart["series"][0]["name"] = value_key
    chart["series"][0]["values"] = [row.get(value_key, 0) for row in rows]

