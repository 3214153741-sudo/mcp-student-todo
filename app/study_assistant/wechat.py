"""Local inbox for notifications forwarded by a paired phone."""
import hashlib
import json
from datetime import datetime, timezone
from .db import connect

def init_wechat(path):
    with connect(path) as conn:
        conn.executescript("""
          CREATE TABLE IF NOT EXISTS wechat_chats(name TEXT PRIMARY KEY NOT NULL);
          CREATE TABLE IF NOT EXISTS wechat_inbox(
            id INTEGER PRIMARY KEY, chat TEXT NOT NULL REFERENCES wechat_chats(name) ON DELETE CASCADE,
            event_key TEXT NOT NULL UNIQUE, body TEXT NOT NULL, posted_at TEXT NOT NULL);
        """)

def receive(path, item):
    if not isinstance(item, dict):
        raise ValueError("通知格式错误")
    chat, body = item.get("chat"), item.get("body")
    stamp = item.get("timestamp")
    if not isinstance(chat, str) or not 0 < len(chat.strip()) <= 160:
        raise ValueError("会话名无效")
    if not isinstance(body, str) or not 0 < len(body.strip()) <= 12000:
        raise ValueError("正文长度无效")
    if type(stamp) not in (int, float) or not 946684800 <= stamp <= 4102444800:
        raise ValueError("需要 Unix 秒时间戳")
    chat, body = chat.strip(), body.strip()
    posted = datetime.fromtimestamp(stamp, timezone.utc).isoformat()
    key = hashlib.sha256(json.dumps([chat, body, posted], ensure_ascii=False).encode()).hexdigest()
    with connect(path) as conn:
        cur = conn.execute("""INSERT OR IGNORE INTO wechat_inbox(chat,event_key,body,posted_at)
            SELECT name,?,?,? FROM wechat_chats WHERE name=?""",(key,body,posted,chat))
        return bool(cur.rowcount)

