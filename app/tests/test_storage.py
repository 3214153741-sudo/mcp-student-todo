import sqlite3

import pytest

from study_assistant.db import (
    connect, delete_course, delete_task, import_items, list_courses, list_tasks,
    save_course, save_task,
)
from study_assistant.timeutils import display_deadline


def source():
    return {"fingerprint": "notification-1", "source_type": "个人备忘", "label": "模拟课程群",
            "text": "下周五提交报告", "reference_at": "2026-11-07T10:00:00+08:00"}


def test_task_course_crud_and_literal_chinese_search(db_path):
    task_id = save_task(db_path, {"title": "提交报告 100%_完成", "course": "计算机网络", "kind": "作业",
                                  "due_at": "2026-11-13 23:59", "source_quote": "教师要求先完成实验"})
    row = list_tasks(db_path)[0]
    assert display_deadline(row["due_at"]) == "2026-11-13 23:59"
    assert list_tasks(db_path, query="100%_")[0]["id"] == task_id
    assert list_tasks(db_path, query="教师要求")[0]["id"] == task_id
    assert list_tasks(db_path, query="网络")[0]["id"] == task_id
    assert not list_tasks(db_path, query="' OR 1=1 --")
    save_task(db_path, dict(row, status="已完成"), task_id)
    assert list_tasks(db_path, status="已完成")[0]["id"] == task_id
    course = list_courses(db_path)[0]
    assert (course["task_count"], course["done_count"]) == (1, 1)
    delete_course(db_path, course["id"])
    assert list_tasks(db_path)[0]["course"] == ""
    delete_task(db_path, task_id)
    assert list_tasks(db_path) == []


def test_import_is_atomic_and_repeated_import_is_idempotent(db_path):
    task = {"title": "提交报告", "course": "网络", "kind": "作业", "due_at": "2026-11-13 23:59"}
    assert import_items(db_path, [task], [{"name": "网络", "assessment": "作业30%"}], source()) == (1, 0)
    assert import_items(db_path, [dict(task, notes="新的措辞")], [], source()) == (0, 1)
    with pytest.raises(ValueError):
        import_items(db_path, [dict(task, title="另一项任务"), dict(task, due_at="2026-11-30")], [{"name": "不应保存"}], source())
    assert len(list_tasks(db_path)) == 1
    assert [course["name"] for course in list_courses(db_path)] == ["网络"]


def test_import_preserves_user_course_information(db_path):
    save_course(db_path, {"name": "网络", "assessment": "已核对的评分规则"})
    import_items(db_path, [], [{"name": "网络", "assessment": "AI另一套规则", "exam_scope": "第一至五章"}], source())
    course = list_courses(db_path)[0]
    assert course["assessment"] == "已核对的评分规则"
    assert course["exam_scope"] == "第一至五章"


def test_same_media_reimport_with_new_reference_does_not_duplicate(db_path):
    task = {"title": "提交报告", "due_at": "2026-11-13 23:59"}
    first = dict(source(), fingerprint="reference-one", content_hash="same-media")
    second = dict(source(), fingerprint="reference-two", content_hash="same-media")
    assert import_items(db_path, [task], [], first) == (1, 0)
    assert import_items(db_path, [task], [], second) == (0, 1)
    with connect(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM sources").fetchone()[0] == 1


@pytest.mark.parametrize("data", [
    {"title": ""}, {"title": "x", "due_at": "2026-11-13"},
    {"title": "x", "due_at": "2026-02-30 10:00"},
    {"title": "x", "reminder_minutes": -1}, {"title": "x", "reminder_minutes": True},
    {"title": "x", "status": "invalid"}, {"title": "x", "course": "a" * 101},
])
def test_invalid_tasks_never_write(db_path, data):
    with pytest.raises(ValueError):
        save_task(db_path, data)
    assert list_tasks(db_path) == []


def test_delete_task_cleans_up_source_and_notifications(db_path):
    import_items(db_path, [{"title": "任务"}], [], source())
    task = list_tasks(db_path)[0]
    with connect(db_path) as conn:
        conn.execute("INSERT INTO notifications(task_id,task_revision,created_at) VALUES (?,1,'now')", (task["id"],))
    delete_task(db_path, task["id"])
    with connect(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM notifications").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM sources").fetchone()[0] == 0
