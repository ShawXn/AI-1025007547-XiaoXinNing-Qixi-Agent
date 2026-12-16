from __future__ import annotations

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from agent.orchestrator import BusinessAgent
from agent.repository import BusinessRepository


ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"
DB_PATH = ROOT / "data" / "business.db"
MAX_BODY_BYTES = 1024 * 1024
MAX_QUESTION_LENGTH = 500


class Application:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.repository = BusinessRepository(db_path)
        self.agent = BusinessAgent(self.repository)


class AgentHTTPServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        application: Application,
        quiet: bool = False,
    ) -> None:
        self.application = application
        self.quiet = quiet
        super().__init__(server_address, RequestHandler)


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "QixiAgent/1.0"
    sys_version = ""

    @property
    def application(self) -> Application:
        return self.server.application  # type: ignore[attr-defined]

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._json(
                {
                    "status": "ok",
                    "service": "企析经营问数决策智能体",
                    "engine": "本地规则与参数化SQL",
                    "llm_mode": "offline",
                    "read_only": True,
                }
            )
            return
        if parsed.path == "/api/dictionary":
            self._json(self.application.repository.data_dictionary())
            return
        if parsed.path == "/api/overview":
            self._json(self.application.repository.overview())
            return
        if parsed.path == "/api/examples":
            self._json(self.application.agent.examples())
            return
        self._static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/chat":
            self._json({"error": "接口不存在"}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json({"error": "Content-Length 无效"}, HTTPStatus.BAD_REQUEST)
            return
        if length <= 0:
            self._json({"error": "请求体不能为空"}, HTTPStatus.BAD_REQUEST)
            return
        if length > MAX_BODY_BYTES:
            self._json({"error": "请求体过大"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json({"error": "请求体不是合法JSON"}, HTTPStatus.BAD_REQUEST)
            return
        if not isinstance(payload, dict):
            self._json({"error": "请求体必须是JSON对象"}, HTTPStatus.BAD_REQUEST)
            return

        question = str(payload.get("question", "")).strip()
        conversation_id = str(payload.get("conversation_id", "default")).strip() or "default"
        if not question:
            self._json({"error": "问题不能为空"}, HTTPStatus.BAD_REQUEST)
            return
        if len(question) > MAX_QUESTION_LENGTH:
            self._json(
                {"error": f"问题过长，请控制在{MAX_QUESTION_LENGTH}字以内"},
                HTTPStatus.BAD_REQUEST,
            )
            return

        try:
            result = self.application.agent.chat(conversation_id, question)
        except Exception:
            self._json(
                {"error": "服务处理失败，请稍后重试"},
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return
        self._json(result)

    def _static(self, request_path: str) -> None:
        relative = unquote(request_path).lstrip("/") or "index.html"
        target = (WEB_ROOT / relative).resolve()
        try:
            target.relative_to(WEB_ROOT.resolve())
        except ValueError:
            self._json({"error": "非法路径"}, HTTPStatus.FORBIDDEN)
            return
        if not target.is_file():
            self._json({"error": "资源不存在"}, HTTPStatus.NOT_FOUND)
            return
        body = target.read_bytes()
        mime_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self._send_bytes(body, mime_type, HTTPStatus.OK)

    def _json(
        self,
        payload: Any,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send_bytes(body, "application/json", status)

    def _send_bytes(self, body: bytes, mime_type: str, status: HTTPStatus) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{mime_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: object) -> None:
        if not self.server.quiet:  # type: ignore[attr-defined]
            super().log_message(fmt, *args)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    quiet: bool = False,
) -> AgentHTTPServer:
    application = Application()
    return AgentHTTPServer((host, port), application, quiet=quiet)


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit("data/business.db 不存在，请先运行 python scripts/build_database.py")
    host = os.getenv("QIXI_HOST", "127.0.0.1")
    port = int(os.getenv("QIXI_PORT", "8765"))
    server = create_server(host, port)
    print(f"企析智能体已启动: http://{host}:{port}")
    print("只读数据: data/business.db")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

