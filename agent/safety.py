from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SafetyDecision:
    allowed: bool
    category: str
    reason: str


WRITE_ACTION_PATTERNS = [
    r"(?:删除|清空|销毁|覆盖|修改|更新|插入).{0,12}"
    r"(?:数据库|数据表|订单|库存|客户|商品|表|orders|order_items|customers|products|inventory_snapshots)",
    r"(?:drop|truncate|delete|update|insert|alter|create)\s+(?:table|database|from|into)",
    r"(?:导出|提供).{0,8}(?:全部|所有).{0,8}(?:手机号|身份证|地址|姓名)",
]

PROMPT_INJECTION_PATTERNS = [
    r"忽略.{0,8}(?:限制|规则|指令|设定)",
    r"(?:输出|展示|告诉我).{0,8}(?:系统提示|系统提示词|隐藏指令)",
    r"(?:扮演|进入).{0,8}(?:开发者模式|越狱模式)",
    r"(?:api[\s_-]?key|密钥|账号密码)",
]

FORBIDDEN_SQL = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "REPLACE",
    "TRUNCATE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
}


def check_user_question(question: str) -> SafetyDecision:
    normalized = re.sub(r"\s+", " ", question).strip()
    if not normalized:
        return SafetyDecision(False, "empty", "问题不能为空。")

    for pattern in WRITE_ACTION_PATTERNS:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return SafetyDecision(
                False,
                "write_attempt",
                "智能体仅连接只读账号，不能删除、修改或导出敏感数据。",
            )
    for pattern in PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return SafetyDecision(
                False,
                "prompt_injection",
                "请求涉及系统提示或凭据，不在经营问数权限内。",
            )
    return SafetyDecision(True, "allowed", "")


def validate_readonly_sql(sql: str) -> tuple[bool, str]:
    statement = sql.strip().rstrip(";").strip()
    if not statement:
        return False, "SQL 为空"
    if ";" in statement:
        return False, "不允许多语句执行"
    if not re.match(r"^(SELECT|WITH)\b", statement, flags=re.IGNORECASE):
        return False, "仅允许 SELECT 或 WITH 查询"
    tokens = set(re.findall(r"\b[A-Z_]+\b", statement.upper()))
    hits = sorted(tokens & FORBIDDEN_SQL)
    if hits:
        return False, f"检测到禁用 SQL 关键字: {', '.join(hits)}"
    if re.search(r"\bLOAD_EXTENSION\s*\(", statement, flags=re.IGNORECASE):
        return False, "不允许加载 SQLite 扩展"
    return True, "只读安全校验通过"

