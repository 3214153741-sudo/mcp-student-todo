from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Iterable

from .timeutils import parse_deadline, utc_text

STATUSES = ("待办", "进行中", "已完成")
KINDS = ("作业", "考试", "复习", "课程要求", "其他")
SOURCE_TYPES = ("个人备忘", "学习通", "智慧树", "微信通知")


@contextmanager
def connect(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(path: Path) -> None:
    with connect(path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                assessment TEXT NOT NULL DEFAULT '',
                exam_scope TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY,
                fingerprint TEXT NOT NULL UNIQUE,
                source_type TEXT NOT NULL,
                label TEXT NOT NULL,
                text TEXT NOT NULL,
                reference_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
                source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,
                kind TEXT NOT NULL CHECK(kind IN ('作业','考试','复习','课程要求','其他')),
                status TEXT NOT NULL DEFAULT '待办' CHECK(status IN ('待办','进行中','已完成')),
                due_at TEXT,
                notes TEXT NOT NULL DEFAULT '',
                source_quote TEXT NOT NULL DEFAULT '',
                needs_review INTEGER NOT NULL DEFAULT 0,
                reminder_minutes INTEGER NOT NULL DEFAULT 60,
                reminder_revision INTEGER NOT NULL DEFAULT 1,
                import_key TEXT UNIQUE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS tasks_due ON tasks(status, due_at);
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY,
                task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                task_revision INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                read_at TEXT,
                email_status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                retry_at TEXT,
                claimed_at TEXT,
                UNIQUE(task_id, task_revision)
            );
        """)


def _text(value, limit: int, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label}必须是文本。")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{label}不能超过 {limit} 个字符。")
    return value


def validate_task(data: dict) -> dict:
    title = _text(data.get("title", ""), 200, "任务名称")
    if not title:
        raise ValueError("任务名称不能为空。")
    kind = data.get("kind", "其他")
    status = data.get("status", "待办")
    if kind not in KINDS or status not in STATUSES:
        raise ValueError("任务类型或状态无效。")
    minutes = data.get("reminder_minutes", 60)
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 0 <= minutes <= 43200:
        raise ValueError("提前提醒分钟数需为 0–43200 的整数。")
    due = parse_deadline(data.get("due_at"))
    return {
        "title": title,
        "course": _text(data.get("course", ""), 100, "课程名称"),
        "kind": kind,
        "status": status,
        "due_at": utc_text(due) if due else None,
        "notes": _text(data.get("notes", ""), 4000, "任务说明"),
        "source_quote": _text(data.get("source_quote", ""), 2000, "来源片段"),
        "needs_review": bool(data.get("needs_review", False)),
        "reminder_minutes": minutes,
    }


def validate_course(data: dict) -> dict:
    result = {key: _text(data.get(key, ""), limit, label) for key, limit, label in (
        ("name", 100, "课程名称"), ("assessment", 4000, "评分规则"),
        ("exam_scope", 4000, "考试范围"), ("notes", 4000, "课程备注"),
    )}
    if not result["name"]:
        raise ValueError("课程名称不能为空。")
    return result


def _upsert_course(conn, data: dict) -> int:
    conn.execute("INSERT OR IGNORE INTO courses(name) VALUES (?)", (data["name"],))
    course_id = conn.execute("SELECT id FROM courses WHERE name = ?", (data["name"],)).fetchone()[0]
    # Imports fill missing information and never overwrite a user's existing notes.
    for key in ("assessment", "exam_scope", "notes"):
        if data.get(key):
            conn.execute(f"UPDATE courses SET {key} = ? WHERE id = ? AND {key} = ''", (data[key], course_id))
    return course_id


def save_course(path: Path, data: dict, course_id: int | None = None) -> int:
    data = validate_course(data)
    with connect(path) as conn:
        if course_id is None:
            conn.execute("INSERT INTO courses(name, assessment, exam_scope, notes) VALUES (:name,:assessment,:exam_scope,:notes)", data)
            return conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        cursor = conn.execute("UPDATE courses SET name=:name, assessment=:assessment, exam_scope=:exam_scope, notes=:notes WHERE id=:id", dict(data, id=course_id))
        if not cursor.rowcount:
            raise ValueError("课程已不存在，请刷新页面。")
        return course_id


def list_courses(path: Path) -> list[dict]:
    with connect(path) as conn:
        return [dict(row) for row in conn.execute("""
            SELECT c.*, count(t.id) AS task_count,
                sum(CASE WHEN t.status='已完成' THEN 1 ELSE 0 END) AS done_count
            FROM courses c LEFT JOIN tasks t ON t.course_id = c.id
            GROUP BY c.id ORDER BY c.name
        """)]


def delete_course(path: Path, course_id: int) -> None:
    with connect(path) as conn:
        conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))


def save_task(path: Path, data: dict, task_id: int | None = None) -> int:
    data = validate_task(data)
    with connect(path) as conn:
        course_id = _upsert_course(conn, {"name": data["course"]}) if data["course"] else None
        values = dict(data, course_id=course_id, now=utc_text())
        if task_id is None:
            conn.execute("""INSERT INTO tasks(title, course_id, kind, status, due_at, notes,
                source_quote, needs_review, reminder_minutes, created_at, updated_at)
                VALUES (:title,:course_id,:kind,:status,:due_at,:notes,:source_quote,
                :needs_review,:reminder_minutes,:now,:now)""", values)
            return conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        old = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not old:
            raise ValueError("任务已不存在，请刷新页面。")
        reminder_changed = any(old[key] != values[key] for key in ("due_at", "reminder_minutes"))
        reactivated = old["status"] == "已完成" and data["status"] != "已完成"
        values.update(id=task_id, bump=int(reminder_changed or reactivated))
        conn.execute("""UPDATE tasks SET title=:title, course_id=:course_id, kind=:kind,
            status=:status, due_at=:due_at, notes=:notes, source_quote=:source_quote,
            needs_review=:needs_review, reminder_minutes=:reminder_minutes,
            reminder_revision=reminder_revision+:bump, updated_at=:now WHERE id=:id""", values)
        if reminder_changed or reactivated or data["status"] == "已完成":
            conn.execute("DELETE FROM notifications WHERE task_id = ?", (task_id,))
        return task_id


def list_tasks(path: Path, *, query: str = "", course_id: int | None = None,
               status: str = "全部", kind: str = "全部", pending_only: bool = False) -> list[dict]:
    clauses, params = [], []
    if pending_only:
        clauses.append("t.status != '已完成'")
    if query.strip():
        escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("(t.title LIKE ? ESCAPE '\\' OR t.notes LIKE ? ESCAPE '\\' OR t.source_quote LIKE ? ESCAPE '\\' OR c.name LIKE ? ESCAPE '\\')")
        params.extend([f"%{escaped}%"] * 4)
    if course_id is not None:
        clauses.append("t.course_id = ?")
        params.append(course_id)
    for column, value, allowed in (("status", status, STATUSES), ("kind", kind, KINDS)):
        if value != "全部":
            if value not in allowed:
                raise ValueError("筛选条件无效。")
            clauses.append(f"t.{column} = ?")
            params.append(value)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connect(path) as conn:
        return [dict(row) for row in conn.execute("""
            SELECT t.*, coalesce(c.name, '') AS course,
                coalesce(s.source_type, '个人备忘') AS source_type,
                coalesce(s.label, '手动创建') AS source_label,
                s.reference_at AS source_reference_at
            FROM tasks t LEFT JOIN courses c ON t.course_id = c.id
            LEFT JOIN sources s ON t.source_id = s.id
        """ + where + " ORDER BY (t.status='已完成'), (t.due_at IS NULL), t.due_at, t.id DESC", params)]


def delete_task(path: Path, task_id: int) -> None:
    with connect(path) as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.execute("DELETE FROM sources WHERE id NOT IN (SELECT source_id FROM tasks WHERE source_id IS NOT NULL)")


def import_items(path: Path, tasks: Iterable[dict], courses: Iterable[dict], source: dict) -> tuple[int, int]:
    # Validate the entire batch first: one bad row must not cause a partial import.
    tasks = [validate_task(task) for task in tasks]
    courses = [validate_course(course) for course in courses]
    if not tasks and not courses:
        raise ValueError("请至少选择一项任务或课程。")
    if source["source_type"] not in SOURCE_TYPES:
        raise ValueError("来源类型无效。")
    with connect(path) as conn:
        for course in courses:
            _upsert_course(conn, course)
        conn.execute("""INSERT OR IGNORE INTO sources
            (fingerprint, source_type, label, text, reference_at, created_at)
            VALUES (?,?,?,?,?,?)""", (source["fingerprint"], source["source_type"],
            source["label"][:200], source.get("text", "")[:30000], source["reference_at"], utc_text()))
        source_id = conn.execute("SELECT id FROM sources WHERE fingerprint=?", (source["fingerprint"],)).fetchone()[0]
        inserted = 0
        for task in tasks:
            course_id = _upsert_course(conn, {"name": task["course"]}) if task["course"] else None
            # Stable across model wording changes in notes; repeat imports are idempotent.
            identity = [source.get("content_hash", source["fingerprint"]), task["title"], task["course"], task["kind"], task["due_at"]]
            import_key = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
            cursor = conn.execute("""INSERT OR IGNORE INTO tasks
                (title,course_id,source_id,kind,status,due_at,notes,source_quote,needs_review,
                reminder_minutes,import_key,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                task["title"], course_id, source_id, task["kind"], task["status"], task["due_at"],
                task["notes"], task["source_quote"], task["needs_review"], task["reminder_minutes"],
                import_key, utc_text(), utc_text()))
            inserted += cursor.rowcount
        conn.execute("DELETE FROM sources WHERE id=? AND NOT EXISTS (SELECT 1 FROM tasks WHERE source_id=?)", (source_id, source_id))
        return inserted, len(tasks) - inserted
