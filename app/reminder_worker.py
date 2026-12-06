"""Run separately so Streamlit reruns never create duplicate schedulers."""

import json
import logging
import os
from pathlib import Path
import sys

from apscheduler.schedulers.blocking import BlockingScheduler

from study_assistant.config import get_settings
from study_assistant.db import init_db
from study_assistant.reminders import deliver_pending_emails, prepare_due_notifications
from study_assistant.timeutils import utc_text


def tick(settings):
    prepare_due_notifications(settings.db_path)
    sent, failed = deliver_pending_emails(settings)
    status = {"at": utc_text(), "pid": os.getpid(), "email_enabled": settings.email_ready,
              "sent_last_tick": sent, "failed_last_tick": failed}
    temporary = settings.data_dir / f"worker-{os.getpid()}.tmp"
    temporary.write_text(json.dumps(status), encoding="utf-8")
    temporary.replace(settings.data_dir / "worker-status.json")


def main():
    settings = get_settings()
    init_db(settings.db_path)
    # Do not log raw provider errors, task content, or email credentials.
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    def safe_tick():
        try:
            tick(settings)
        except Exception as exc:
            print(f"Reminder worker tick failed: {type(exc).__name__}", file=sys.stderr, flush=True)

    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(safe_tick, "interval", seconds=30, max_instances=1, coalesce=True)
    safe_tick()
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    main()
