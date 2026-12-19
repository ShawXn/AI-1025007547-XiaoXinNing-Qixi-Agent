from __future__ import annotations

import json
import sys
import threading
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_server


EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
VIEWPORTS = [
    {"name": "desktop", "width": 1440, "height": 1100},
    {"name": "mobile", "width": 390, "height": 844},
]


def inspect(page, viewport: dict) -> dict:
    page.set_viewport_size({"width": viewport["width"], "height": viewport["height"]})
    page.goto(BASE_URL + "/?scene=workbench", wait_until="networkidle")
    page.wait_for_selector(".message-status", timeout=10000)
    page.wait_for_timeout(500)
    result = page.evaluate(
        """
        () => ({
          innerWidth: window.innerWidth,
          clientWidth: document.documentElement.clientWidth,
          scrollWidth: document.documentElement.scrollWidth,
          revenue: document.querySelector('#kpi-revenue')?.textContent.trim(),
          margin: document.querySelector('#kpi-margin')?.textContent.trim(),
          evidence: document.querySelector('#evidence-content')?.innerText.trim(),
          chartTitle: document.querySelector('#chart-title')?.textContent.trim(),
          rowCount: document.querySelectorAll('#table-body tbody tr').length,
          icons: document.querySelectorAll('svg.lucide').length,
          topnavDisplay: getComputedStyle(document.querySelector('.topnav')).display
        })
        """
    )
    result["name"] = viewport["name"]
    return result


server = create_server("127.0.0.1", 0, quiet=True)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
host, port = server.server_address
BASE_URL = f"http://{host}:{port}"

try:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            executable_path=str(EDGE),
            args=["--disable-gpu"],
        )
        reports = []
        for viewport in VIEWPORTS:
            page = browser.new_page(viewport={"width": viewport["width"], "height": viewport["height"]})
            reports.append(inspect(page, viewport))
            page.close()
        browser.close()
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)

print(json.dumps(reports, ensure_ascii=False, indent=2))
output_dir = ROOT / "evaluation"
output_dir.mkdir(exist_ok=True)
(output_dir / "ui_qa.json").write_text(
    json.dumps(
        {"generated_at": datetime.now().isoformat(timespec="seconds"), "reports": reports},
        ensure_ascii=False,
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
for report in reports:
    assert report["scrollWidth"] <= report["clientWidth"] + 1, report
    assert report["rowCount"] == 4, report
    assert "指标定义" in report["evidence"], report
    assert report["icons"] > 0, report
    assert report["revenue"] != "--", report
assert reports[1]["topnavDisplay"] == "none", reports[1]

