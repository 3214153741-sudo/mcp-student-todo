from pathlib import Path
import json

from streamlit.testing.v1 import AppTest

from study_assistant.timeutils import local_now
from study_assistant.db import list_tasks, save_task
from study_assistant.config import get_settings
from study_assistant.llm_profiles import save_profile

ROOT = Path(__file__).resolve().parent.parent
NAV = {"待办": "nav_待办", "导入": "nav_导入", "我的": "nav_我的"}


def go(app, name):
    return app.sidebar.button(key=NAV[name]).click().run()


def app_at(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDY_DATA_DIR", str(tmp_path))
    for key in ["DASHSCOPE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"]:
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("AI_PROVIDER", "qwen")
    monkeypatch.setenv("SMTP_ENABLED", "false")
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()


def test_three_pages_and_settings_render(tmp_path, monkeypatch):
    app = app_at(tmp_path, monkeypatch)
    assert not app.exception
    for name in ["导入", "我的", "待办"]:
        go(app, name)
        assert not app.exception
    go(app, "我的")
    for section in ["模型", "提醒", "课程"]:
        app.radio[0].set_value(section).run()
        assert not app.exception


def test_date_time_task_creation_and_calendar_day_filter(tmp_path, monkeypatch):
    app = app_at(tmp_path, monkeypatch)
    next(button for button in app.button if button.label == "＋ 新建任务").click().run()
    next(field for field in app.text_input if field.label == "任务名称 *").set_value("提交报告")
    app.checkbox(key="edit_new_has_due").check().run()
    next(field for field in app.text_input if field.label == "任务名称 *").set_value("提交报告")
    app.date_input(key="edit_new_date").set_value(local_now().date())
    app.time_input(key="edit_new_time").set_value(local_now().time().replace(second=0, microsecond=0, tzinfo=None))
    next(button for button in app.button if button.label == "保存任务").click().run()
    assert not app.exception
    row, = list_tasks(get_settings().db_path)
    assert row["title"] == "提交报告" and row["due_at"]
    app.button(key=f"day_{local_now():%Y%m}_{local_now().day}").click().run()
    assert not app.exception
    assert any("提交报告" in markdown.value for markdown in app.markdown)


def test_minimal_model_settings_save_without_echoing_secret(tmp_path, monkeypatch):
    app = app_at(tmp_path, monkeypatch)
    go(app, "我的")
    app.radio[0].set_value("模型").run()
    app.selectbox[0].set_value("openai").run()
    key = next(field for field in app.text_input if field.label == "API Key")
    key.set_value("sk-ui-test-not-real")
    next(button for button in app.button if button.label == "使用此配置").click().run()
    assert not app.exception
    assert any("配置已使用" in message.value for message in app.success)
    assert next(field for field in app.text_input if field.label == "API Key").value == "sk-ui-test-not-real"
    assert "password" not in str(next(field for field in app.text_input if field.label == "API Key").proto)


def test_unified_manual_import_uses_one_request_and_confirmation(tmp_path, monkeypatch):
    app = app_at(tmp_path, monkeypatch)
    save_profile(get_settings().db_path, {"provider": "openai", "name": "测试", "model": "test", "base_url": "https://api.openai.com/v1"}, "test-key")
    app.session_state.session_keys = {"openai": "test-key"}
    calls = []
    class Response:
        status_code = 200
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def iter_lines(self, **kwargs):
            content = json.dumps({"tasks": [{"title": "提交报告", "source_quote": "明天20:00提交报告"}]})
            yield "data: " + json.dumps({"choices": [{"delta": {"content": content}, "finish_reason": "stop"}]})
            yield "data: [DONE]"
    monkeypatch.setattr("requests.post", lambda *args, **kwargs: calls.append(kwargs) or Response())
    go(app, "导入")
    next(area for area in app.text_area if area.label == "通知文字").set_value("明天20:00提交报告")
    next(button for button in app.button if button.label == "提取任务").click().run()
    assert not app.exception and len(calls) == 1
    generation = app.session_state.import_preview["generation"]
    app.checkbox(key=f"select_{generation}_0").check().run()
    next(button for button in app.button if button.label == "保存选中内容").click().run()
    assert not app.exception and list_tasks(get_settings().db_path)[0]["title"] == "提交报告"
