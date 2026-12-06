from datetime import datetime, timezone
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer

import requests
from streamlit.testing.v1 import AppTest

from study_assistant.db import connect
from study_assistant.wechat import init_wechat
from wechat_bridge import handler

def test_notification_to_import_draft(db_path, monkeypatch):
    monkeypatch.setenv("STUDY_DATA_DIR",str(db_path.parent))
    monkeypatch.setenv("AI_PROVIDER","qwen")
    monkeypatch.setenv("DASHSCOPE_API_KEY","test-placeholder")
    from study_assistant.config import get_settings
    path = get_settings().db_path
    init_wechat(path)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    app.sidebar.button(key="nav_导入").click().run()

    next(x for x in app.text_input if x.label=="订阅群名或私聊备注").set_value("课程群")
    next(x for x in app.button if x.label=="订阅会话").click().run()
    with ThreadingHTTPServer(("127.0.0.1",0),handler(path,"test-token")) as server:
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_port}/wechat"
            msg={"chat":"课程群","body":"下周二交实验报告","timestamp":1795248000}
            def post(data,token="test-token"):
                return requests.post(url,json=data,headers={"Authorization":"Bearer "+token},timeout=3).status_code
            assert post(msg,"wrong")==401
            assert post(dict(msg,chat="另一群"))==204
            assert post(msg)==201 and post(msg)==204
        finally:
            server.shutdown();thread.join()
    app.run()
    next(x for x in app.button if x.label=="载入这条通知").click().run()
    assert not app.exception
    assert next(x for x in app.text_area if x.label=="核对后发送的通知正文").value==msg["body"]
    assert app.session_state["wx_draft"]["chat"]=="课程群"
    with connect(path) as conn:
        assert conn.execute("SELECT count(*) FROM wechat_inbox").fetchone()[0]==1
        assert conn.execute("SELECT count(*) FROM tasks").fetchone()[0]==0
    def model(settings, *,text,attachment,source_type,reference_at):
        assert text==msg["body"] and source_type=="微信通知"
        assert int(reference_at.timestamp())==msg["timestamp"]
        return {"warnings":[], "courses":[], "tasks":[{"title":"提交实验报告","course":"网络","kind":"作业",
                "due_at":"2026-11-24 20:00","notes":"","source_quote":text,"selected":True,"needs_review":False}]}
    monkeypatch.setattr("study_assistant.ui.extract_with_ai",model)
    app.button(key="wx_extract").click().run()
    assert not app.exception
    next(x for x in app.button if x.label=="保存选中内容").click().run()
    assert not app.exception
    with connect(path) as conn:
        saved=conn.execute("SELECT t.title,s.label,s.source_type FROM tasks t JOIN sources s ON t.source_id=s.id").fetchone()
        assert tuple(saved)==("提交实验报告","课程群","微信通知")

