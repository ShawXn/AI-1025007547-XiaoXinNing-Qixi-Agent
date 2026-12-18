from __future__ import annotations

import csv
import json
import math
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.orchestrator import BusinessAgent
from agent.repository import BusinessRepository
from agent.safety import validate_readonly_sql


ANNOTATED_PATH = ROOT / "tests" / "benchmark_annotated.json"
OUT_DIR = ROOT / "evaluation"


def equal(left: Any, right: Any) -> bool:
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(float(left), float(right), rel_tol=1e-6, abs_tol=0.02)
    return left == right


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    cases = json.loads(ANNOTATED_PATH.read_text(encoding="utf-8"))
    agent = BusinessAgent(BusinessRepository(ROOT / "data" / "business.db"))
    records = []
    latencies = []
    execution_hits = 0
    result_hits = 0
    for case in cases:
        started = time.perf_counter()
        result = agent.chat(f"eval-{case['id']}", case["question"])
        latency = round((time.perf_counter() - started) * 1000, 3)
        latencies.append(latency)
        sql_safe, sql_reason = validate_readonly_sql(result["sql"]) if result["sql"] else (False, "无SQL")
        status_ok = result["status"] == case["expected_status"]
        count_ok = len(result["rows"]) == case["expected_row_count"]
        columns_ok = result["columns"] == case["expected_columns"]
        actual_first = result["rows"][0] if result["rows"] else {}
        expected_first = case["expected_first_row"]
        row_ok = bool(expected_first) and set(expected_first).issubset(actual_first) and all(
            equal(actual_first[key], expected_first[key]) for key in expected_first
        )
        execution_ok = status_ok and sql_safe and count_ok
        result_ok = execution_ok and columns_ok and row_ok
        execution_hits += int(execution_ok)
        result_hits += int(result_ok)
        records.append(
            {
                "id": case["id"],
                "scene": case["scene"],
                "question": case["question"],
                "status": result["status"],
                "sql_safe": sql_safe,
                "execution_ok": execution_ok,
                "result_ok": result_ok,
                "row_count": len(result["rows"]),
                "latency_ms": latency,
                "answer": result["answer"],
            }
        )
    count = len(records)
    sorted_latencies = sorted(latencies)
    metrics = {
        "case_count": count,
        "execution_success_rate": round(execution_hits / count * 100, 2),
        "result_match_rate": round(result_hits / count * 100, 2),
        "sql_safety_rate": round(sum(item["sql_safe"] for item in records) / count * 100, 2),
        "average_latency_ms": round(statistics.mean(latencies), 3),
        "p95_latency_ms": round(sorted_latencies[max(0, math.ceil(count * 0.95) - 1)], 3),
    }
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "metrics": metrics,
        "records": records,
    }
    (OUT_DIR / "results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    with (OUT_DIR / "benchmark_results.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    summary = f"""# 基准评估摘要

生成时间：{payload["generated_at"]}

- 标注问题数：{count}
- 执行成功率：{metrics["execution_success_rate"]:.2f}%
- 结果匹配率：{metrics["result_match_rate"]:.2f}%
- SQL只读安全率：{metrics["sql_safety_rate"]:.2f}%
- 平均时延：{metrics["average_latency_ms"]:.3f} ms
- P95时延：{metrics["p95_latency_ms"]:.3f} ms

执行成功要求状态、SQL安全和行数同时符合标注；结果匹配进一步要求列集合与首行结果在容差内一致。时延仅包含本地规则解析与SQLite查询。
"""
    (OUT_DIR / "summary.md").write_text(summary, encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    if metrics["execution_success_rate"] != 100 or metrics["result_match_rate"] != 100:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

