from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "business.db"

EXPECTED_COUNTS = {
    "orders": 2448,
    "order_items": 4855,
    "customers": 360,
    "products": 12,
    "inventory_snapshots": 432,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    connection = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    counts = {
        table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in EXPECTED_COUNTS
    }
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
    date_range = connection.execute("SELECT MIN(order_date), MAX(order_date) FROM orders").fetchone()
    customer_names = connection.execute(
        "SELECT customer_name_masked FROM customers LIMIT 5"
    ).fetchall()
    connection.close()

    checks = {
        "database_exists": DB_PATH.exists(),
        "integrity_check": integrity,
        "foreign_key_errors": len(foreign_key_errors),
        "row_counts": counts,
        "row_counts_match_expected": counts == EXPECTED_COUNTS,
        "order_date_range": list(date_range),
        "masked_customer_samples": [row[0] for row in customer_names],
        "sha256": sha256(DB_PATH),
    }
    if not checks["database_exists"]:
        raise RuntimeError("数据库不存在")
    if checks["integrity_check"] != "ok":
        raise RuntimeError(f"完整性检查失败: {checks['integrity_check']}")
    if checks["foreign_key_errors"] != 0:
        raise RuntimeError(f"外键检查失败: {checks['foreign_key_errors']}")
    if not checks["row_counts_match_expected"]:
        raise RuntimeError(f"规模不符合预期: {counts}")
    print(json.dumps(checks, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
