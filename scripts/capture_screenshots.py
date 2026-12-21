from __future__ import annotations

import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_server


EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
OUT = ROOT / "screenshots"
SHOTS = [
    ("01_workbench.png", "?scene=workbench", 1440, 1100),
    ("02_inventory_sql.png", "?scene=inventory&tab=sql", 1440, 1100),
    ("03_dictionary.png", "?scene=dictionary", 1440, 1000),
    ("04_mobile.png", "?scene=workbench", 390, 844),
]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    server = create_server("127.0.0.1", 0, quiet=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    base_url = f"http://{host}:{port}"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                executable_path=str(EDGE),
                args=["--disable-gpu"],
            )
            for name, query, width, height in SHOTS:
                page = browser.new_page(viewport={"width": width, "height": height})
                page.goto(base_url + "/" + query, wait_until="networkidle")
                page.wait_for_timeout(900)
                page.screenshot(path=str(OUT / name), full_page=False)
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    print(f"已生成{len(SHOTS)}张真实运行截图: {OUT}")


if __name__ == "__main__":
    main()
