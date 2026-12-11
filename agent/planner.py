from __future__ import annotations

import calendar
import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any


REGION_NAMES = ["华东", "华南", "华北", "西南"]
CATEGORY_NAMES = ["办公用品", "数码配件", "家居生活", "食品饮料"]
CHANNEL_NAMES = ["线上商城", "门店", "企业采购"]
TIER_NAMES = ["普通会员", "银卡会员", "金卡会员", "企业客户"]
PRODUCT_NAMES = [
    "轻办公键盘",
    "桌面收纳套装",
    "便携标签机",
    "降噪耳机 Lite",
    "氮化镓充电器",
    "桌面扩展坞",
    "恒温马克杯",
    "护眼台灯",
    "香氛加湿器",
    "挂耳咖啡礼盒",
    "坚果能量组合",
    "低糖茶饮箱装",
]


@dataclass
class QueryPlan:
    original_question: str
    intent: str
    dimension: str
    metric: str
    time_start: str
    time_end: str
    time_label: str
    filters: dict[str, str] = field(default_factory=dict)
    top_n: int = 5
    compare_mode: str = ""
    needs_clarification: bool = False
    clarifying_question: str = ""
    missing_slots: list[str] = field(default_factory=list)
    confidence: float = 0.9

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "QueryPlan":
        return cls(**payload)


def normalize_question(question: str) -> str:
    return re.sub(r"\s+", "", question).replace("（", "(").replace("）", ")")


def quarter_bounds(year: int, quarter: int) -> tuple[str, str]:
    if quarter not in {1, 2, 3, 4}:
        raise ValueError(f"无效季度: {quarter}")
    start_month = (quarter - 1) * 3 + 1
    end_month = start_month + 2
    return (
        f"{year:04d}-{start_month:02d}-01",
        f"{year:04d}-{end_month:02d}-{calendar.monthrange(year, end_month)[1]:02d}",
    )


def month_bounds(year: int, month: int) -> tuple[str, str]:
    if not 1 <= month <= 12:
        raise ValueError(f"无效月份: {month}")
    return (
        f"{year:04d}-{month:02d}-01",
        f"{year:04d}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}",
    )


def current_quarter_bounds(business_date: date) -> tuple[str, str]:
    return quarter_bounds(business_date.year, (business_date.month - 1) // 3 + 1)


def previous_quarter_bounds(business_date: date) -> tuple[str, str]:
    quarter = (business_date.month - 1) // 3 + 1
    if quarter == 1:
        return quarter_bounds(business_date.year - 1, 4)
    return quarter_bounds(business_date.year, quarter - 1)


def previous_month_bounds(business_date: date) -> tuple[str, str]:
    if business_date.month == 1:
        return month_bounds(business_date.year - 1, 12)
    return month_bounds(business_date.year, business_date.month - 1)


def parse_time_window(
    text: str,
    business_date: date,
) -> tuple[str, str, str, bool]:
    explicit_range = re.search(
        r"(20\d{2}-\d{2}-\d{2})(?:至|到|~|－|-)(20\d{2}-\d{2}-\d{2})",
        text,
    )
    if explicit_range:
        start, end = explicit_range.groups()
        return start, end, f"{start} 至 {end}", True

    quarter_match = re.search(r"(20\d{2})年?\s*[Qq]\s*([1-4])", text)
    if quarter_match:
        year, quarter = int(quarter_match.group(1)), int(quarter_match.group(2))
        start, end = quarter_bounds(year, quarter)
        return start, end, f"{year}年Q{quarter}", True

    chinese_quarter = re.search(r"(20\d{2})年?\s*(?:第)?([一二三四1-4])季度?", text)
    if chinese_quarter:
        year = int(chinese_quarter.group(1))
        mapping = {"一": 1, "二": 2, "三": 3, "四": 4}
        token = chinese_quarter.group(2)
        quarter = mapping.get(token, int(token) if token.isdigit() else 1)
        start, end = quarter_bounds(year, quarter)
        return start, end, f"{year}年Q{quarter}", True

    short_quarter = re.search(r"(?:^|[^0-9])[Qq]([1-4])", text)
    if short_quarter:
        quarter = int(short_quarter.group(1))
        start, end = quarter_bounds(business_date.year, quarter)
        return start, end, f"{business_date.year}年Q{quarter}", True

    month_match = re.search(r"(20\d{2})年(\d{1,2})月", text)
    if month_match:
        year, month = int(month_match.group(1)), int(month_match.group(2))
        start, end = month_bounds(year, month)
        return start, end, f"{year}年{month}月", True

    if "上季度" in text:
        start, end = previous_quarter_bounds(business_date)
        quarter = (int(end[5:7]) - 1) // 3 + 1
        return start, end, f"{end[:4]}年Q{quarter}", True

    if "上个月" in text:
        start, end = previous_month_bounds(business_date)
        return start, end, f"{end[:4]}年{int(end[5:7])}月", True

    if "本季度" in text or "当前季度" in text:
        start, end = current_quarter_bounds(business_date)
        quarter = (business_date.month - 1) // 3 + 1
        return start, end, f"{business_date.year}年Q{quarter}", True

    if "今年" in text:
        start = f"{business_date.year:04d}-01-01"
        return start, business_date.isoformat(), f"{business_date.year}年（截至{business_date.isoformat()}）", True

    if "去年" in text:
        year = business_date.year - 1
        return f"{year}-01-01", f"{year}-12-31", f"{year}年", True

    recent_months = re.search(r"近(\d{1,2})个月", text)
    if recent_months:
        months = int(recent_months.group(1))
        start_date = business_date - timedelta(days=months * 30)
        return (
            start_date.isoformat(),
            business_date.isoformat(),
            f"近{months}个月",
            True,
        )

    year_match = re.search(r"(20\d{2})年(?!\d{1,2}月)", text)
    if year_match:
        year = int(year_match.group(1))
        return f"{year}-01-01", f"{year}-12-31", f"{year}年", True

    start, end = current_quarter_bounds(business_date)
    quarter = (business_date.month - 1) // 3 + 1
    return start, end, f"{business_date.year}年Q{quarter}（默认）", False


def infer_intent(text: str) -> str:
    if "库存" in text or "补货" in text or "积压" in text or "周转" in text:
        return "inventory"
    if "毛利" in text and any(word in text for word in ("下滑", "下降", "恶化", "跌幅")):
        return "margin_decline"
    if "复购" in text or "客群" in text or "客户层级" in text or "高价值客户" in text:
        return "customer"
    if "趋势" in text or "走势" in text or "每月" in text or "月度" in text:
        return "trend"
    if any(phrase in text for phrase in ("各区域", "各品类", "各渠道", "各客户层级")):
        return "ranking"
    if any(word in text for word in ("最高", "最低", "排名", "前", "top", "贡献")):
        return "ranking"
    return "summary"


def infer_dimension(text: str, intent: str) -> str:
    if intent == "inventory":
        return "products"
    if "区域" in text or "大区" in text:
        return "regions"
    if "品类" in text or "类别" in text:
        return "categories"
    if "渠道" in text:
        return "channels"
    if "客户层级" in text or "会员" in text or "客群" in text:
        return "customer_tier"
    if "产品" in text or "商品" in text or "sku" in text.lower():
        return "products"
    if "每月" in text or "月度" in text or "各月" in text:
        return "months"
    return "categories"


def infer_metric(text: str) -> str:
    if "毛利率" in text:
        return "gross_margin"
    if "毛利" in text:
        return "gross_profit"
    if "复购" in text:
        return "repurchase_rate"
    if "客单价" in text:
        return "avg_order_value"
    if "折扣" in text:
        return "avg_discount"
    if "销量" in text or "件数" in text:
        return "units"
    if "订单" in text:
        return "order_count"
    if "客户" in text:
        return "active_customers"
    return "revenue"


def extract_filters(text: str) -> dict[str, str]:
    filters: dict[str, str] = {}
    for region in REGION_NAMES:
        if region in text:
            filters["region"] = region
            break
    for category in CATEGORY_NAMES:
        if category in text:
            filters["category"] = category
            break
    for channel in CHANNEL_NAMES:
        if channel in text:
            filters["channel"] = channel
            break
    for tier in TIER_NAMES:
        if tier in text:
            filters["customer_tier"] = tier
            break
    for product in PRODUCT_NAMES:
        if normalize_question(product) in text:
            filters["product_name"] = product
            break
    return filters


def extract_top_n(text: str) -> int:
    patterns = [
        r"(?:前|top)\s*(\d{1,2})",
        r"(?:最高的|最低的|下降最快的|增长最快的|最大的|最小的)\s*(\d{1,2})\s*(?:个|项|条|名)",
        r"(?:最长|最短|最高|最低)\s*(\d{1,2})\s*(?:个|项|条|名)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return max(1, min(20, int(match.group(1))))
    return 5


def plan_question(question: str, business_date: date) -> QueryPlan:
    text = normalize_question(question)
    start, end, label, has_time = parse_time_window(text, business_date)
    intent = infer_intent(text)
    dimension = infer_dimension(text, intent)
    metric = infer_metric(text)
    filters = extract_filters(text)
    top_n = extract_top_n(text)
    compare_mode = "yoy" if "同比" in text else ("previous" if "环比" in text else "")

    plan = QueryPlan(
        original_question=question,
        intent=intent,
        dimension=dimension,
        metric=metric,
        time_start=start,
        time_end=end,
        time_label=label,
        filters=filters,
        top_n=top_n,
        compare_mode=compare_mode,
        confidence=0.95 if has_time else 0.86,
    )

    if intent == "margin_decline" and not has_time:
        plan.needs_clarification = True
        plan.missing_slots = ["time_window"]
        plan.clarifying_question = (
            "为避免把不同季度混在一起，请确认分析期间。"
            "例如回复“2026年Q1”或“2026年Q1，华东区”；若看全国，可不写区域。"
        )
    return plan

