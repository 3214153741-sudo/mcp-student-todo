from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import parseaddr
import smtplib
import ssl
from pathlib import Path

from .config import Settings
from .db import connect
from .timeutils import display_deadline, local_now, parse_deadline, utc_text


def prepare_due_notifications(path: Path, now: datetime | None = None) -> int:
    now = now or local_now()
    created = 0
    with connect(path) as conn:
        rows = conn.execute("SELECT * FROM tasks WHERE status != '已完成' AND due_at IS NOT NULL").fetchall()
        for row in rows:
            due = parse_deadline(row["due_at"])
            if due - timedelta(minutes=row["reminder_minutes"]) > now:
                continue
            cursor = conn.execute("""INSERT OR IGNORE INTO notifications(task_id,task_revision,created_at)
                VALUES (?,?,?)""", (row["id"], row["reminder_revision"], utc_text(now)))
            created += cursor.rowcount
    return created


def list_notifications(path: Path, unread_only: bool = True) -> list[dict]:
    where = " AND n.read_at IS NULL" if unread_only else ""
    with connect(path) as conn:
        return [dict(row) for row in conn.execute("""SELECT n.*, t.title, t.due_at,
            coalesce(c.name, '') AS course FROM notifications n JOIN tasks t ON n.task_id=t.id
            LEFT JOIN courses c ON t.course_id=c.id
            WHERE t.status != '已完成' AND n.task_revision=t.reminder_revision""" + where + " ORDER BY n.created_at DESC, n.id DESC")]


def mark_all_read(path: Path) -> None:
    with connect(path) as conn:
        conn.execute("UPDATE notifications SET read_at=? WHERE read_at IS NULL", (utc_text(),))


def _mail_address(value: str) -> str:
    if "\r" in value or "\n" in value:
        raise ValueError("邮件地址无效。")
    address = parseaddr(value)[1]
    if not address or "@" not in address or "," in value or ";" in value:
        raise ValueError("请配置一个有效的邮件地址。")
    return address


def send_email(settings: Settings, notification: dict) -> None:
    sender, recipient = _mail_address(settings.smtp_from), _mail_address(settings.smtp_to)
    message = EmailMessage()
    message["From"], message["To"] = sender, recipient
    message["Subject"] = "学业管家 · DDL 提醒"
    message.set_content(
        f"任务：{notification['title']}\n课程：{notification['course'] or '未分类'}\n"
        f"截止：{display_deadline(notification['due_at'])}（北京时间）\n\n"
        "请打开学业管家查看详情。本邮件不包含聊天原文或附件。"
    )
    context = ssl.create_default_context()
    if settings.smtp_mode == "ssl":
        client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=context)
    elif settings.smtp_mode == "starttls":
        client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
    else:
        raise ValueError("邮件仅支持 SSL 或 STARTTLS。")
    with client:
        if settings.smtp_mode == "starttls":
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)


def deliver_pending_emails(settings: Settings, now: datetime | None = None, sender=None) -> tuple[int, int]:
    if not settings.email_ready:
        return 0, 0
    now = now or local_now()
    sender = sender or send_email
    sent, failed = 0, 0
    # A short write transaction leases a delivery. SMTP runs outside the transaction.
    for _ in range(20):
        with connect(settings.db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("""SELECT n.id, n.attempts, t.title, t.due_at,
                coalesce(c.name, '') AS course FROM notifications n
                JOIN tasks t ON t.id=n.task_id LEFT JOIN courses c ON c.id=t.course_id
                WHERE t.status!='已完成' AND n.task_revision=t.reminder_revision AND n.attempts<3
                AND (n.email_status='pending'
                    OR (n.email_status='failed' AND n.retry_at<=?)
                    OR (n.email_status='sending' AND n.claimed_at<=?))
                ORDER BY n.id LIMIT 1""", (utc_text(now), utc_text(now - timedelta(minutes=5)))).fetchone()
            if not row:
                break
            item = dict(row)
            conn.execute("UPDATE notifications SET email_status='sending', claimed_at=?, attempts=attempts+1 WHERE id=?", (utc_text(now), item["id"]))
        try:
            sender(settings, item)
        except (OSError, ValueError, smtplib.SMTPException):
            with connect(settings.db_path) as conn:
                conn.execute("UPDATE notifications SET email_status='failed',retry_at=? WHERE id=?",
                             (utc_text(now + timedelta(minutes=2 ** (item["attempts"] + 1))), item["id"]))
            failed += 1
        else:
            with connect(settings.db_path) as conn:
                conn.execute("UPDATE notifications SET email_status='sent',retry_at=NULL WHERE id=?", (item["id"],))
            sent += 1
    return sent, failed
