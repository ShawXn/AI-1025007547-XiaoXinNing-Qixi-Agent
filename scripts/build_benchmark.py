from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.orchestrator import BusinessAgent
from agent.repository import BusinessRepository


QUESTIONS_PATH = ROOT / "tests" / "benchmark_questions.json"
ANNOTATED_PATH = ROOT / "tests" / "benchmark_annotated.json"


def main() -> None:
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    if len(questions) < 20:
        raise RuntimeError("基准问题不足20条")
    agent = BusinessAgent(BusinessRepository(ROOT / "data" / "business.db"))
    annotated = []
    for case in questions:
        result = agent.chat(f"benchmark-{case['id']}", case["question"])
        if result["status"] != case["expected_status"]:
            raise RuntimeError(f"{case['id']} 状态异常: {result['status']}")
        if not result["rows"]:
            raise RuntimeError(f"{case['id']} 没有返回结果")
        annotated.append(
            {
                **case,
                "reference_sql": result["sql"],
                "reference_params": result["sql_params"],
                "expected_columns": result["columns"],
                "expected_row_count": len(result["rows"]),
                "expected_first_row": result["rows"][0],
                "metric_definition": result["metric_definition"],
            }
        )
    ANNOTATED_PATH.write_text(
        json.dumps(annotated, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"已生成{len(annotated)}条问题-SQL-结果标注: {ANNOTATED_PATH}")


if __name__ == "__main__":
    main()

