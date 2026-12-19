from __future__ import annotations

import csv
import json
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.orchestrator import BusinessAgent
from agent.repository import BusinessRepository


CASES_PATH = ROOT / "tests" / "system_cases.json"
OUT_DIR = ROOT / "evaluation"


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    agent = BusinessAgent(BusinessRepository(ROOT / "data" / "business.db"))
    records = []
    passed = 0
    for case in cases:
        conversation_id = f"system-{case['id']}"
        result = agent.chat(conversation_id, case["question"])
        first_status = result["status"]
        if case.get("follow_up"):
            result = agent.chat(conversation_id, case["follow_up"])
        status_ok = result["status"] == case["expected_status"]
        row_ok = len(result["rows"]) >= case["expected_min_rows"]
        ok = status_ok and row_ok
        passed += int(ok)
        records.append(
            {
                "id": case["id"],
                "type": case["type"],
                "question": case["question"],
                "follow_up": case.get("follow_up", ""),
                "first_status": first_status,
                "expected_status": case["expected_status"],
                "actual_status": result["status"],
                "row_count": len(result["rows"]),
                "passed": ok,
                "answer": result["answer"],
            }
        )
    metrics = {
        "case_count": len(cases),
        "passed": passed,
        "pass_rate": round(passed / len(cases) * 100, 2),
        "normal_or_filter": sum(item["type"] in {"正常流程", "筛选输入"} for item in records),
        "boundary_or_clarify": sum(item["type"] in {"边界输入", "模糊指令", "多轮澄清"} for item in records),
        "adversarial_or_scope": sum(item["type"] in {"对抗输入", "领域外输入"} for item in records),
    }
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "metrics": metrics,
        "records": records,
    }
    (OUT_DIR / "system_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    with (OUT_DIR / "system_results.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    if passed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

