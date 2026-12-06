from dataclasses import replace
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import smtplib

from study_assistant.config import Settings
from study_assistant.db import list_tasks, save_task
from study_assistant.reminders import deliver_pending_emails, list_notifications, mark_all_read, prepare_due_notifications
from study_assistant.timeutils import LOCAL_TZ

NOW = datetime(2026, 11, 7, 10, tzinfo=LOCAL_TZ)


def test_due_window_is_exact_and_idempotent(db_path):
    save_task(db_path, {"title": "DDL", "due_at": "2026-11-07 11:00", "reminder_minutes": 60})
    assert prepare_due_notifications(db_path, NOW - timedelta(seconds=1)) == 0
    assert prepare_due_notifications(db_path, NOW) == 1
    assert prepare_due_notifications(db_path, NOW) == 0
    assert len(list_notifications(db_path)) == 1
    mark_all_read(db_path)
    assert not list_notifications(db_path)
    assert len(list_notifications(db_path, unread_only=False)) == 1


def test_complete_and_reschedule_cancel_old_reminders(db_path):
    task_id = save_task(db_path, {"title": "DDL", "due_at": "2026-11-07 11:00"})
    prepare_due_notifications(db_path, NOW)
    task = list_tasks(db_path)[0]
    save_task(db_path, dict(task, due_at="2026-11-08 11:00"), task_id)
    assert not list_notifications(db_path, unread_only=False)
    assert prepare_due_notifications(db_path, NOW) == 0
    assert prepare_due_notifications(db_path, NOW + timedelta(days=1)) == 1
    task = list_tasks(db_path)[0]
    save_task(db_path, dict(task, status="已完成"), task_id)
    assert prepare_due_notifications(db_path, NOW + timedelta(days=2)) == 0
    assert not list_notifications(db_path, unread_only=False)


def mail_settings(db_path):
    return Settings(db_path.parent, smtp_enabled=True, smtp_host="smtp.example.com", smtp_from="demo@example.com", smtp_to="test@example.com")


def test_email_disabled_by_default_and_success_not_repeated(db_path):
    save_task(db_path, {"title": "DDL", "due_at": "2026-11-07 10:00"})
    prepare_due_notifications(db_path, NOW)
    sent = []
    sender = lambda settings, row: sent.append(row["id"])
    assert deliver_pending_emails(Settings(db_path.parent), NOW, sender) == (0, 0)
    assert not sent
    assert deliver_pending_emails(mail_settings(db_path), NOW, sender) == (1, 0)
    assert deliver_pending_emails(mail_settings(db_path), NOW, sender) == (0, 0)
    assert len(sent) == 1


def test_failed_email_retries_later_with_bound(db_path):
    save_task(db_path, {"title": "DDL", "due_at": "2026-11-07 10:00"})
    prepare_due_notifications(db_path, NOW)

    def fail(settings, item):
        raise smtplib.SMTPException("sensitive provider detail")

    settings = mail_settings(db_path)
    assert deliver_pending_emails(settings, NOW, fail) == (0, 1)
    assert deliver_pending_emails(settings, NOW + timedelta(minutes=1), fail) == (0, 0)
    assert deliver_pending_emails(settings, NOW + timedelta(minutes=2), fail) == (0, 1)
    assert deliver_pending_emails(settings, NOW + timedelta(minutes=6), fail) == (0, 1)
    assert deliver_pending_emails(settings, NOW + timedelta(days=1), fail) == (0, 0)


def test_concurrent_workers_do_not_double_claim(db_path):
    save_task(db_path, {"title": "DDL", "due_at": "2026-11-07 10:00"})
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: prepare_due_notifications(db_path, NOW), range(2)))
    assert sum(results) == 1
    deliveries = []
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: deliver_pending_emails(mail_settings(db_path), NOW, lambda settings, row: deliveries.append(row["id"])), range(2)))
    assert len(deliveries) == 1
