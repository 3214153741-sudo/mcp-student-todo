"""Analytics queries (adapted from stats.sql) and local backup/calendar exporters."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
import io
import json
from pathlib import Path

from .db import connect, list_courses, list_tasks
from .timeutils import LOCAL_TZ, UTC, display_deadline, local_now, parse_deadline, utc_text


def available_months(path: Path, now: datetime | None = None) -> list[str]:
    """Return sorted YYYY-MM list covering existing due dates and current Beijing month."""
    current = (now or local_now()).astimezone(LOCAL_TZ).strftime("%Y-%m")
    months = {current}
    with connect(path) as conn:
        for row in conn.execute(
            "SELECT DISTINCT strftime('%Y-%m', due_at, '+8 hours') AS m FROM tasks WHERE due_at IS NOT NULL"
        ):
            if row["m"]:
                months.add(row["m"])
    return sorted(months, reverse=True)


def _validate_month(month: str) -> str:
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError as exc:
        raise ValueError("月份格式需为 YYYY-MM。") from exc
    return month


def monthly_completion(path: Path, month: str, now: datetime | None = None) -> dict:
    """Monthly completion rate matching prototype-design/设计文档/stats.sql (Beijing time)."""
    month = _validate_month(month)
    now_utc = utc_text((now or local_now()).astimezone(UTC))
    with connect(path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COUNT(CASE WHEN status = '已完成' THEN 1 END) AS completed,
                   COUNT(CASE WHEN status != '已完成' THEN 1 END) AS pending,
                   COUNT(CASE WHEN status != '已完成' AND due_at IS NOT NULL AND due_at < ? THEN 1 END) AS overdue,
                   ROUND(100.0 * COUNT(CASE WHEN status = '已完成' THEN 1 END) / NULLIF(COUNT(*), 0), 1) AS completion_pct
            FROM tasks
            WHERE strftime('%Y-%m', due_at, '+8 hours') = ?
            """,
            (now_utc, month),
        ).fetchone()
        undated = conn.execute(
            "SELECT COUNT(*) AS n FROM tasks WHERE due_at IS NULL AND status != '已完成'"
        ).fetchone()["n"]
    return {
        "month": month,
        "total": int(row["total"]),
        "completed": int(row["completed"]),
        "pending": int(row["pending"]),
        "overdue": int(row["overdue"]),
        "completion_pct": float(row["completion_pct"]) if row["completion_pct"] is not None else None,
        "undated_pending": int(undated),
    }


def monthly_kind_breakdown(path: Path, month: str) -> list[dict]:
    """Task distribution by kind within a Beijing calendar month."""
    month = _validate_month(month)
    with connect(path) as conn:
        rows = conn.execute(
            """
            WITH monthly AS (
                SELECT kind FROM tasks WHERE strftime('%Y-%m', due_at, '+8 hours') = ?
            )
            SELECT kind,
                   COUNT(*) AS count,
                   ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM monthly), 1) AS pct
            FROM monthly
            GROUP BY kind
            ORDER BY count DESC, kind ASC
            """,
            (month,),
        ).fetchall()
    return [{"kind": r["kind"], "count": int(r["count"]), "pct": float(r["pct"])} for r in rows]


def six_month_trend(path: Path, month: str) -> list[dict]:
    """Six-month trend ending at `month` (inclusive), filling empty months with zero."""
    month = _validate_month(month)
    with connect(path) as conn:
        rows = conn.execute(
            """
            WITH RECURSIVE months(m) AS (
                SELECT date(? || '-01', '-5 months')
                UNION ALL
                SELECT date(m, '+1 month') FROM months WHERE m < date(? || '-01')
            )
            SELECT strftime('%Y-%m', m) AS month,
                   COUNT(t.id) AS total,
                   COUNT(CASE WHEN t.status = '已完成' THEN 1 END) AS completed
            FROM months
            LEFT JOIN tasks t ON strftime('%Y-%m', t.due_at, '+8 hours') = strftime('%Y-%m', m)
            GROUP BY m
            ORDER BY m ASC
            """,
            (month, month),
        ).fetchall()
    return [
        {
            "month": r["month"],
            "total": int(r["total"]),
            "completed": int(r["completed"]),
        }
        for r in rows
    ]


def course_progress(path: Path, now: datetime | None = None) -> list[dict]:
    """Per-course progress overview across all recorded tasks."""
    now_utc = utc_text((now or local_now()).astimezone(UTC))
    with connect(path) as conn:
        rows = conn.execute(
            """
            SELECT coalesce(c.name, '未分类') AS course,
                   COUNT(t.id) AS total,
                   COUNT(CASE WHEN t.status = '已完成' THEN 1 END) AS completed,
                   COUNT(CASE WHEN t.status != '已完成' AND t.due_at IS NOT NULL AND t.due_at < ? THEN 1 END) AS overdue,
                   ROUND(100.0 * COUNT(CASE WHEN t.status = '已完成' THEN 1 END) / NULLIF(COUNT(t.id), 0), 1) AS completion_pct
            FROM tasks t
            LEFT JOIN courses c ON t.course_id = c.id
            GROUP BY coalesce(c.name, '未分类')
            ORDER BY (total - completed) DESC, overdue DESC, course ASC
            """,
            (now_utc,),
        ).fetchall()
    return [
        {
            "course": r["course"],
            "total": int(r["total"]),
            "completed": int(r["completed"]),
            "overdue": int(r["overdue"]),
            "completion_pct": float(r["completion_pct"]) if r["completion_pct"] is not None else None,
        }
        for r in rows
    ]


def export_tasks_csv(tasks: list[dict]) -> bytes:
    """Export tasks as UTF-8-SIG CSV so Excel opens Chinese text cleanly."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ID", "任务名称", "所属课程", "类型", "状态", "截止时间(北京时间)", "提前提醒(分钟)", "来源", "备注"])
    for t in tasks:
        writer.writerow([
            t.get("id", ""),
            t.get("title", ""),
            t.get("course", "") or "未分类",
            t.get("kind", ""),
            t.get("status", ""),
            display_deadline(t.get("due_at")) or "时间待定",
            t.get("reminder_minutes", 60),
            t.get("source_type", "个人备忘"),
            (t.get("notes", "") or "").replace("\r", " ").replace("\n", " "),
        ])
    return buffer.getvalue().encode("utf-8-sig")


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", r"\,")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
    )


def export_tasks_ics(tasks: list[dict], now: datetime | None = None) -> str:
    """Export dated tasks as an RFC 5545 iCalendar (.ics) file."""
    stamp = (now or local_now()).astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ZhiBanKeChuang//StudyAssistant//ZH",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:学业管家待办DDL",
    ]
    for t in tasks:
        due = parse_deadline(t.get("due_at"))
        if due is None:
            continue
        due_utc = due.astimezone(UTC)
        start_utc = due_utc - timedelta(minutes=30)
        prefix = "[已完成] " if t.get("status") == "已完成" else ""
        summary = f"{prefix}{t.get('title', '未命名任务')}"
        if t.get("course"):
            summary += f"（{t['course']}）"
        desc_parts = [
            f"类型：{t.get('kind', '其他')}",
            f"状态：{t.get('status', '待办')}",
            f"提前提醒：{t.get('reminder_minutes', 60)} 分钟",
        ]
        if t.get("notes"):
            desc_parts.append(f"说明：{t['notes']}")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:study-assistant-task-{t.get('id', 'x')}-r{t.get('reminder_revision', 1)}@local",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{start_utc.strftime('%Y%m%dT%H%M%SZ')}",
            f"DTEND:{due_utc.strftime('%Y%m%dT%H%M%SZ')}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(chr(10).join(desc_parts))}",
            f"STATUS:{'COMPLETED' if t.get('status') == '已完成' else 'CONFIRMED'}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def export_backup_json(path: Path) -> bytes:
    """Export courses and tasks as UTF-8 JSON without API keys, tokens, or SMTP secrets."""
    payload = {
        "schema": "study-assistant-backup-v1",
        "exported_at": local_now().isoformat(timespec="seconds"),
        "courses": list_courses(path),
        "tasks": [
            {
                "id": t["id"],
                "title": t["title"],
                "course": t.get("course", ""),
                "kind": t["kind"],
                "status": t["status"],
                "due_at_beijing": display_deadline(t.get("due_at")) or None,
                "due_at_utc": t.get("due_at"),
                "reminder_minutes": t.get("reminder_minutes", 60),
                "reminder_revision": t.get("reminder_revision", 1),
                "needs_review": bool(t.get("needs_review", False)),
                "source_type": t.get("source_type", "个人备忘"),
                "source_label": t.get("source_label", "手动创建"),
                "source_quote": t.get("source_quote", ""),
                "notes": t.get("notes", ""),
            }
            for t in list_tasks(path)
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
