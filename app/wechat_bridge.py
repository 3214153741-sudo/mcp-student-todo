"""Run in a terminal and pair an Android phone via USB port forwarding."""
import hmac
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from study_assistant.config import get_settings
from study_assistant.wechat import init_wechat, receive

def handler(path, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != "/wechat":
                return self.send_error(404)
            auth = self.headers.get("Authorization","").encode()
            if not hmac.compare_digest(auth, ("Bearer " + token).encode()):
                return self.send_error(401)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 98304:
                    return self.send_error(413)
                self.connection.settimeout(5)
                item = json.loads(self.rfile.read(size).decode("utf-8"))
                added = receive(path, item)
            except (ValueError, RecursionError, TimeoutError):
                return self.send_error(400)
            self.send_response(201 if added else 204)
            self.end_headers()
    return Handler

if __name__ == "__main__":
    db = get_settings().db_path
    init_wechat(db)
    token = secrets.token_urlsafe(32)
    with ThreadingHTTPServer(("127.0.0.1",8503),handler(db,token)) as server:
        print("微信通知接收器  http://127.0.0.1:8503/wechat")
        print("手机请求头 Authorization: Bearer",token,flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

