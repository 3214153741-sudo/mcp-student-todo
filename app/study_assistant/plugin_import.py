"""Loopback-only receiver for explicit, user-initiated browser imports."""
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
from urllib.parse import urlsplit

from .db import connect, init_db
from .timeutils import utc_text

TOKEN_HEADER = "X-Study-Token"


def init_imports(path: Path) -> str:
    init_db(path)
    with connect(path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS pending_imports (
            id INTEGER PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)""")
        token_path = path.parent / "extension-token"
        try:
            token = token_path.read_text(encoding="ascii").strip()
            if len(token) < 32:
                raise ValueError
        except (OSError, ValueError):
            token = secrets.token_urlsafe(32)
            token_path.write_text(token, encoding="ascii")
        return token


def list_pending(path: Path) -> list[dict]:
    init_imports(path)
    with connect(path) as conn:
        return [{"id": row["id"], "created_at": row["created_at"], **json.loads(row["payload"])}
                for row in conn.execute("SELECT * FROM pending_imports ORDER BY id DESC")]


def remove_pending(path: Path, import_id: int) -> None:
    with connect(path) as conn:
        conn.execute("DELETE FROM pending_imports WHERE id=?", (import_id,))


def _local_or_https(value: str) -> str:
    parsed = urlsplit(value)
    local = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}
    if not local and parsed.scheme != "https":
        raise ValueError("在线接收地址必须使用 HTTPS。")
    return value.rstrip("/")


def make_handler(path: Path, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "StudyAssistant/1"

        def log_message(self, *_args):
            return  # Never log page content, tokens or URLs.

        def _json(self, status: int, data: dict):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            # Extension origins are not web pages; never grant website script access.
            origin = self.headers.get("Origin", "")
            if origin.startswith(("chrome-extension://", "moz-extension://", "safari-web-extension://")):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Allow", "POST, OPTIONS")
            origin = self.headers.get("Origin", "")
            if origin.startswith(("chrome-extension://", "moz-extension://", "safari-web-extension://")):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", f"Content-Type,{TOKEN_HEADER},X-Study-Extension")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Max-Age", "600")
            self.end_headers()

        def do_GET(self):
            if self.path != "/extension/token" or self.headers.get("X-Study-Extension") != "1":
                self._json(404, {"error": "Not found"})
                return
            # Custom-header preflight prevents ordinary websites from reading this.
            self._json(200, {"token": token})

        def do_POST(self):
            if self.path != "/extension/import":
                self._json(404, {"error": "Not found"})
                return
            if not secrets.compare_digest(self.headers.get(TOKEN_HEADER, ""), token):
                self._json(401, {"error": "请重新连接学业管家。"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 100_000:
                    raise ValueError("内容为空或过大。")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("内容格式无效。")
                text = data.get("text", "")
                if not isinstance(text, str) or not text.strip() or len(text) > 50000:
                    raise ValueError("没有可导入的页面文字。")
                url = _local_or_https(data.get("url", ""))
                title = str(data.get("title", "课程页面"))[:200]
                platform = "学习通" if "chaoxing.com" in url else "智慧树" if "zhihuishu.com" in url else ""
                if not platform:
                    raise ValueError("仅支持学习通和智慧树页面。")
                raw_elements = data.get("elements", [])
                if not isinstance(raw_elements, list) or len(raw_elements) > 300:
                    raise ValueError("页面元素格式无效。")
                elements = []
                for element in raw_elements:
                    if not isinstance(element, dict) or not isinstance(element.get("text"), str):
                        continue
                    item = {"kind": str(element.get("kind", "field"))[:30],
                            "text": element["text"][:4000]}
                    for key in ("id", "link"):
                        if isinstance(element.get(key), str):
                            item[key] = element[key][:500]
                    if item["text"].strip():
                        elements.append(item)
                payload = {"url": url, "title": title, "text": text, "platform": platform, "elements": elements}
                with connect(path) as conn:
                    cursor = conn.execute("INSERT INTO pending_imports(payload,created_at) VALUES (?,?)",
                                          (json.dumps(payload, ensure_ascii=False), utc_text()))
                    import_id = cursor.lastrowid
                self._json(200, {"id": import_id, "element_count": len(elements)})
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self._json(400, {"error": str(exc)})
    return Handler


def start_receiver(path: Path, port: int = 8765) -> tuple[ThreadingHTTPServer, str]:
    token = init_imports(path)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(path, token))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, name="extension-receiver", daemon=True).start()
    return server, token
