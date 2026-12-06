import json
from pathlib import Path
import threading
import urllib.error
import urllib.request

from study_assistant.db import init_db
from study_assistant.page_parser import normalize_date, parse_page
from study_assistant.plugin_import import list_pending, remove_pending, start_receiver


def test_local_page_parser_extracts_and_deduplicates():
    result = parse_page("""课程名称：软件工程
作业名称：第三章习题
截止时间：2026年11月13日 23:59
未提交
作业名称：第三章习题
截止时间：2026年11月13日 23:59
未提交""", "学习通")
    assert len(result["tasks"]) == 1
    assert result["tasks"][0]["course"] == "软件工程"
    assert result["tasks"][0]["due_at"] == "2026-11-13 23:59"
    assert normalize_date("2026-11-13 晚上11:59") == "2026-11-13 23:59"
    assert not parse_page("只有课程公告，没有明确时间")["tasks"]


def test_receiver_is_token_protected_and_preview_only(tmp_path):
    path = tmp_path / "study.db"
    init_db(path)
    server, token = start_receiver(path, 0)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    try:
        request = urllib.request.Request(base + "/extension/token", headers={"X-Study-Extension": "1"})
        assert json.load(urllib.request.urlopen(request))["token"] == token
        payload = json.dumps({"url": "https://www.chaoxing.com/course", "title": "课程作业", "text": "作业名称：测试\n截止时间：2026-11-13 23:59", "elements": [{"kind": "tr", "text": "作业名称：测试 截止时间：2026-11-13 23:59"}]}).encode()
        request = urllib.request.Request(base + "/extension/import", data=payload,
            headers={"Content-Type": "application/json", "X-Study-Token": token}, method="POST")
        assert urllib.request.urlopen(request).status == 200
        pending = list_pending(path)
        assert len(pending) == 1 and pending[0]["platform"] == "学习通"
        # Receiving a page never inserts tasks or courses before explicit UI confirmation.
        from study_assistant.db import list_tasks
        assert not list_tasks(path)
        remove_pending(path, pending[0]["id"])
        assert not list_pending(path)
    finally:
        server.shutdown()
        server.server_close()
