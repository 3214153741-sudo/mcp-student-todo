from datetime import datetime
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from study_assistant.analytics import (
    available_months,
    course_progress,
    export_backup_json,
    export_tasks_csv,
    export_tasks_ics,
    monthly_completion,
    monthly_kind_breakdown,
    six_month_trend,
)
from study_assistant.config import get_settings
from study_assistant.db import list_courses, list_tasks, save_course, save_task
from study_assistant.reminders import prepare_due_notifications
from study_assistant.timeutils import LOCAL_TZ

ROOT = Path(__file__).resolve().parent.parent


def test_monthly_completion_empty_and_beijing_boundary(db_path):
    empty = monthly_completion(db_path, "2026-10")
    assert empty["total"] == 0 and empty["completion_pct"] is None

    # 2026-12-31 18:00 UTC == 2027-01-01 02:00 CST (belongs to 2027-01)
    save_task(
        db_path,
        {"title": "跨年任务", "course": "软件工程", "kind": "作业", "due_at": "2026-12-31T18:00:00+00:00"},
    )
    save_task(
        db_path,
        {"title": "十二月已完成", "course": "软件工程", "kind": "复习", "status": "已完成", "due_at": "2026-12-20 12:00"},
    )
    save_task(
        db_path,
        {"title": "十二月逾期", "course": "网络", "kind": "考试", "due_at": "2026-12-05 10:00"},
    )
    save_task(db_path, {"title": "无截止日期", "due_at": None})

    now = datetime(2026, 12, 20, 15, 0, tzinfo=LOCAL_TZ)
    dec = monthly_completion(db_path, "2026-12", now=now)
    jan = monthly_completion(db_path, "2027-01", now=now)

    assert dec["total"] == 2
    assert dec["completed"] == 1
    assert dec["pending"] == 1
    assert dec["overdue"] == 1
    assert dec["completion_pct"] == 50.0
    assert dec["undated_pending"] == 1

    assert jan["total"] == 1
    assert jan["completed"] == 0
    assert jan["completion_pct"] == 0.0
    assert available_months(db_path, now=now)[:2] == ["2027-01", "2026-12"]


def test_monthly_kind_breakdown_and_six_month_trend(db_path):
    save_task(db_path, {"title": "A", "kind": "作业", "due_at": "2026-12-01 10:00"})
    save_task(db_path, {"title": "B", "kind": "作业", "status": "已完成", "due_at": "2026-12-02 10:00"})
    save_task(db_path, {"title": "C", "kind": "考试", "due_at": "2026-12-03 10:00"})
    save_task(db_path, {"title": "D", "kind": "复习", "due_at": "2026-09-15 10:00"})

    kinds = monthly_kind_breakdown(db_path, "2026-12")
    assert kinds[0] == {"kind": "作业", "count": 2, "pct": 66.7}
    assert kinds[1] == {"kind": "考试", "count": 1, "pct": 33.3}

    trend = six_month_trend(db_path, "2027-02")
    assert [row["month"] for row in trend] == [
        "2026-09",
        "2026-10",
        "2026-11",
        "2026-12",
        "2027-01",
        "2027-02",
    ]
    by_month = {row["month"]: row for row in trend}
    assert by_month["2026-09"] == {"month": "2026-09", "total": 1, "completed": 0}
    assert by_month["2026-10"] == {"month": "2026-10", "total": 0, "completed": 0}
    assert by_month["2026-12"] == {"month": "2026-12", "total": 3, "completed": 1}


def test_course_progress_and_exports(db_path):
    save_task(
        db_path,
        {
            "title": "实验;报告,一",
            "course": "软件工程",
            "kind": "作业",
            "notes": "第一行\n第二行",
            "due_at": "2026-12-10 23:59",
        },
    )
    save_task(
        db_path,
        {
            "title": "期末复习",
            "course": "软件工程",
            "kind": "复习",
            "status": "已完成",
            "due_at": "2026-12-18 20:00",
        },
    )
    save_task(db_path, {"title": "自由备忘", "kind": "其他", "due_at": None})

    now = datetime(2026, 12, 20, 10, 0, tzinfo=LOCAL_TZ)
    prog = course_progress(db_path, now=now)
    by_course = {r["course"]: r for r in prog}
    assert by_course["软件工程"]["total"] == 2
    assert by_course["软件工程"]["completed"] == 1
    assert by_course["软件工程"]["overdue"] == 1
    assert by_course["软件工程"]["completion_pct"] == 50.0
    assert by_course["未分类"]["total"] == 1

    tasks = list_tasks(db_path)
    csv_bytes = export_tasks_csv(tasks)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    csv_text = csv_bytes.decode("utf-8-sig")
    assert "实验;报告,一" in csv_text and "时间待定" in csv_text

    ics = export_tasks_ics(tasks, now=now)
    assert "BEGIN:VCALENDAR" in ics and "END:VCALENDAR" in ics
    assert ics.count("BEGIN:VEVENT") == 2
    assert r"实验\;报告\,一（软件工程）" in ics
    assert "STATUS:COMPLETED" in ics

    backup = json.loads(export_backup_json(db_path).decode("utf-8"))
    assert backup["schema"] == "study-assistant-backup-v1"
    assert len(backup["tasks"]) == 3
    assert len(backup["courses"]) == 1
    assert "api_key" not in json.dumps(backup).lower()


def test_beta_ui_review_reminders_delete_reopen_and_course_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDY_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SMTP_ENABLED", "false")
    db_path = get_settings().db_path
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    save_course(db_path, {"name": "软件工程"})
    save_course(db_path, {"name": "操作系统"})
    task_id = save_task(
        db_path,
        {
            "title": "Beta演示任务",
            "course": "软件工程",
            "kind": "作业",
            "due_at": "2026-12-19 20:00",
            "reminder_minutes": 60,
        },
    )
    prepare_due_notifications(db_path, datetime(2026, 12, 20, 10, 0, tzinfo=LOCAL_TZ))
    (tmp_path / "worker-status.json").write_text(
        json.dumps({"at": "2026-12-20T02:00:00+00:00", "pid": 1234, "email_enabled": False}),
        encoding="utf-8",
    )

    # 1. Review page renders metrics, charts, course progress & exports cleanly
    app.sidebar.button(key="nav_复盘").click().run()
    assert not app.exception
    assert any("学习复盘" in t.value for t in app.title)
    assert len(app.metric) == 4

    # 2. Reminders page shows worker status and history
    app.sidebar.button(key="nav_我的").click().run()
    app.radio[0].set_value("提醒").run()
    assert not app.exception
    assert any("运行记录正常" in m.value for m in app.metric)
    assert any("未读 1" in md.value for md in app.markdown)

    # 3. Course duplicate rename shows error cleanly instead of crashing
    app.radio[0].set_value("课程").run()
    first_name = list_courses(db_path)[0]["name"]
    other_name = list_courses(db_path)[1]["name"]
    course_input = next(i for i in app.text_input if i.value == first_name)
    course_input.set_value(other_name)
    next(b for b in app.button if b.label == "保存课程").click().run()
    assert not app.exception
    assert len(app.error) >= 1

    # 4. Complete -> reopen -> edit reminder_minutes -> delete with confirmation
    app.sidebar.button(key="nav_待办").click().run()
    assert not app.exception
    app.button(key=f"done_{task_id}").click().run()
    assert list_tasks(db_path)[0]["status"] == "已完成"

    app.button(key=f"reopen_{task_id}").click().run()
    row = list_tasks(db_path)[0]
    assert row["status"] == "待办" and row["reminder_revision"] >= 2

    app.button(key=f"edit_{task_id}").click().run()
    num = next(n for n in app.number_input if n.label.startswith("提前提醒"))
    num.set_value(120)
    next(b for b in app.button if b.label == "保存任务").click().run()
    row = list_tasks(db_path)[0]
    assert row["reminder_minutes"] == 120 and row["reminder_revision"] >= 3

    app.button(key=f"edit_{task_id}").click().run()
    chk = next(c for c in app.checkbox if "确认删除此任务" in c.label)
    chk.check()
    next(b for b in app.button if b.label == "删除任务").click().run()
    assert not app.exception
    assert list_tasks(db_path) == []
