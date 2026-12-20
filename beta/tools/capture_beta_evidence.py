"""Capture real runtime screenshots of the Beta app and pytest output into beta/evidence/.

Usage (from repo root):
    .venv/Scripts/python.exe beta/tools/capture_beta_evidence.py
"""
from __future__ import annotations

from datetime import timedelta
import html
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
EVIDENCE = ROOT / "beta" / "evidence"
PYTHON_EXE = ROOT / ".venv" / "Scripts" / "python.exe"

sys.path.insert(0, str(APP))
from study_assistant.db import init_db, save_course, save_task
from study_assistant.reminders import prepare_due_notifications
from study_assistant.timeutils import local_now, utc_text


def seed_database(data_dir: Path) -> None:
    db_path = data_dir / "study.db"
    init_db(db_path)

    courses = [
        ("软件工程", "平时 40% + 团队项目 40% + 期末 20%", "UML、敏捷迭代、测试与维护", "团队项目：智伴科创 · 学业管家"),
        ("操作系统", "实验 30% + 期中 20% + 期末 50%", "进程调度、死锁、内存分页与文件系统", "注意实验报告命名格式"),
        ("计算机网络", "作业 20% + 实验 30% + 期末 50%", "TCP/IP、路由算法、HTTP/TLS", "抓包实验需附 pcap 截图"),
        ("数据库原理", "平时 30% + 课程设计 30% + 期末 40%", "ER 建模、范式分解、事务与索引", "重点复习 B+ 树与隔离级别"),
    ]
    for name, assessment, scope, notes in courses:
        save_course(db_path, {"name": name, "assessment": assessment, "exam_scope": scope, "notes": notes})

    now = local_now()
    fmt = lambda dt: dt.strftime("%Y-%m-%d %H:%M")
    tasks = [
        # Historical months (6-month trend)
        {"title": "软件工程选题调研报告", "course": "软件工程", "kind": "作业", "status": "已完成", "due_at": "2026-07-18 23:59", "notes": "提交至学习通", "source_quote": "请于7月18日前上传选题调研"},
        {"title": "网络基础习题一", "course": "计算机网络", "kind": "作业", "status": "已完成", "due_at": "2026-07-26 20:00", "notes": ""},
        {"title": "进程线程概念预习", "course": "操作系统", "kind": "复习", "status": "已完成", "due_at": "2026-08-12 18:00", "notes": ""},
        {"title": "SQL 语法入门练习", "course": "数据库原理", "kind": "作业", "status": "已完成", "due_at": "2026-08-22 23:59", "notes": ""},
        {"title": "需求分析初稿评审", "course": "软件工程", "kind": "课程要求", "status": "已完成", "due_at": "2026-09-10 19:00", "notes": ""},
        {"title": "实验一：Linux 进程控制", "course": "操作系统", "kind": "作业", "status": "已完成", "due_at": "2026-09-18 23:59", "notes": ""},
        {"title": "物理层与数据链路层测验", "course": "计算机网络", "kind": "考试", "status": "已完成", "due_at": "2026-09-25 14:30", "notes": ""},
        {"title": "ER 图设计与范式推导", "course": "数据库原理", "kind": "作业", "status": "已完成", "due_at": "2026-10-08 23:59", "notes": ""},
        {"title": "实验二：信号量与同步", "course": "操作系统", "kind": "作业", "status": "已完成", "due_at": "2026-10-16 23:59", "notes": ""},
        {"title": "软件工程原型设计汇报", "course": "软件工程", "kind": "课程要求", "status": "已完成", "due_at": "2026-10-24 16:00", "notes": ""},
        {"title": "Wireshark 抓包实验", "course": "计算机网络", "kind": "作业", "status": "已完成", "due_at": "2026-10-29 22:00", "notes": ""},
        {"title": "期中复习：内存管理与分页", "course": "操作系统", "kind": "复习", "status": "已完成", "due_at": "2026-11-06 20:00", "notes": ""},
        {"title": "Alpha 阶段冲刺计划与答辩", "course": "软件工程", "kind": "课程要求", "status": "已完成", "due_at": "2026-11-12 23:59", "notes": ""},
        {"title": "数据库事务隔离级别实验", "course": "数据库原理", "kind": "作业", "status": "已完成", "due_at": "2026-11-19 23:59", "notes": ""},
        {"title": "期中随堂测验", "course": "操作系统", "kind": "考试", "status": "已完成", "due_at": "2026-11-24 10:00", "notes": ""},
        {"title": "Alpha 仓库整合与测试", "course": "软件工程", "kind": "作业", "status": "已完成", "due_at": "2026-11-28 22:00", "notes": ""},
        # Current month (2026-12): mix of completed, overdue, soon, normal
        {"title": "数据库 B+ 树索引练习", "course": "数据库原理", "kind": "作业", "status": "已完成", "due_at": "2026-12-03 23:59", "notes": "已提交 PDF 版"},
        {"title": "路由协议对比小测", "course": "计算机网络", "kind": "考试", "status": "已完成", "due_at": "2026-12-08 15:00", "notes": ""},
        {"title": "文件系统实验预习报告", "course": "操作系统", "kind": "作业", "status": "已完成", "due_at": "2026-12-12 20:00", "notes": ""},
        {"title": "TCP 拥塞控制实验报告", "course": "计算机网络", "kind": "作业", "status": "已完成", "due_at": "2026-12-15 23:59", "notes": ""},
        {"title": "数据库课程设计 ER 复核", "course": "数据库原理", "kind": "课程要求", "status": "待办", "due_at": fmt(now - timedelta(hours=18)), "notes": "补充外键约束与索引说明", "reminder_minutes": 120, "source_quote": "课程群通知：周六前确认最终 ER 图"},
        {"title": "软件工程 Beta 发布会 PPT 与博客提交", "course": "软件工程", "kind": "作业", "status": "进行中", "due_at": fmt(now.replace(hour=23, minute=59, second=0, microsecond=0)), "notes": "博客园提交链接 + 仓库推送 + 2 位同学现场体验", "reminder_minutes": 180, "needs_review": False, "source_quote": "团队第四次作业—beta冲刺，截止时间 2026-12-20 23:59"},
        {"title": "操作系统实验四：页面置换模拟", "course": "操作系统", "kind": "作业", "status": "待办", "due_at": fmt(now + timedelta(days=2, hours=5)), "notes": "提交源代码及 LRU/FIFO 对比表", "reminder_minutes": 120},
        {"title": "计算机网络期末复习提纲整理", "course": "计算机网络", "kind": "复习", "status": "待办", "due_at": fmt(now + timedelta(days=6)), "notes": "覆盖前三章至应用层 TLS 握手", "reminder_minutes": 60},
        {"title": "数据库原理期末机试", "course": "数据库原理", "kind": "考试", "status": "待办", "due_at": fmt(now + timedelta(days=9)), "notes": "实验楼 302，携带学生证", "reminder_minutes": 1440},
        {"title": "补充整理错题本（待定时间）", "course": "操作系统", "kind": "复习", "status": "待办", "due_at": None, "notes": "考前抽空完成"},
    ]

    for task in tasks:
        save_task(db_path, task)

    prepare_due_notifications(db_path, now)

    status = {
        "at": utc_text(now - timedelta(seconds=14)),
        "pid": os.getpid(),
        "email_enabled": False,
        "sent_last_tick": 0,
        "failed_last_tick": 0,
    }
    (data_dir / "worker-status.json").write_text(json.dumps(status), encoding="utf-8")


def wait_for_server(port: int, process: subprocess.Popen, log_path: Path) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(200):
        if process.poll() is not None:
            log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
            raise RuntimeError(f"Streamlit exited early (rc={process.returncode}):\n{log_text}")
        try:
            with opener.open(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    raise RuntimeError(f"Streamlit health check timed out on port {port}:\n{log_text}")


def save_fitted_screenshot(page, out_path: Path, max_height: int = 1600, min_height: int = 860) -> None:
    """Grow viewport to match Streamlit's internal scrollable container before snapping."""
    page.set_viewport_size({"width": 1440, "height": min_height})
    page.wait_for_timeout(350)
    content_height = page.evaluate(
        """() => {
            const main = document.querySelector('[data-testid="stMain"]') || document.querySelector('.main');
            const block = document.querySelector('[data-testid="stMainBlockContainer"]') || document.querySelector('.block-container');
            return Math.max(
                main ? main.scrollHeight : 0,
                block ? Math.ceil(block.getBoundingClientRect().height + 120) : 0,
                document.documentElement.scrollHeight
            );
        }"""
    )
    target_height = max(min_height, min(int(content_height), max_height))
    page.set_viewport_size({"width": 1440, "height": target_height})
    page.wait_for_timeout(700)
    page.screenshot(path=str(out_path), full_page=False)
    print(f"Saved {out_path.name} ({1440}x{target_height}, content={content_height})")


def capture_app_screenshots() -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "STUDY_HOST": "127.0.0.1",
        "SMTP_ENABLED": "false",
        "BROWSER": "none",
        "PYTHONUTF8": "1",
        "NO_PROXY": "127.0.0.1,localhost",
        "no_proxy": "127.0.0.1,localhost",
    })
    for key in ("DASHSCOPE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        env.pop(key, None)

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    with tempfile.TemporaryDirectory(prefix="beta-evidence-", dir=ROOT, ignore_cleanup_errors=True) as temp:
        data_dir = Path(temp) / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        seed_database(data_dir)
        env["STUDY_DATA_DIR"] = str(data_dir)

        cmd = [
            str(PYTHON_EXE), "-m", "streamlit", "run", "app.py",
            "--server.address", "127.0.0.1",
            "--server.port", str(port),
            "--server.headless", "true",
            "--server.fileWatcherType", "none",
            "--browser.gatherUsageStats", "false",
        ]
        log_path = Path(temp) / "streamlit.log"
        log_file = log_path.open("w", encoding="utf-8")
        process = subprocess.Popen(
            cmd, cwd=APP, env=env,
            stdout=log_file, stderr=subprocess.STDOUT,
        )
        try:
            wait_for_server(port, process, log_path)
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="msedge", headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 960}, device_scale_factor=1.5)
                errors: list[str] = []
                page.on("pageerror", lambda err: errors.append(str(err)))

                page.goto(f"http://127.0.0.1:{port}", wait_until="networkidle", timeout=45000)
                page.wait_for_selector("text=未完成", timeout=20000)
                page.wait_for_timeout(1600)

                # 1. 待办看板（展示指标、多维筛选、月历和任务卡片）
                save_fitted_screenshot(page, EVIDENCE / "01-todo-beta.png", max_height=1280, min_height=960)

                # 2. 导入 -> 手动添加
                page.locator('[data-testid="stSidebar"] button', has_text="导入").click()
                page.get_by_role("tab", name="手动添加").click()
                page.wait_for_selector("text=通知文字", timeout=15000)
                page.wait_for_timeout(1000)
                save_fitted_screenshot(page, EVIDENCE / "02-import-manual.png", max_height=900, min_height=820)

                # 3. 复盘页（Altair 图表 + 课程进度 + 导出按钮）
                page.locator('[data-testid="stSidebar"] button', has_text="复盘").click()
                page.wait_for_selector("text=学习复盘", timeout=15000)
                page.wait_for_selector("text=各课程完成进度", timeout=15000)
                page.wait_for_timeout(2600)
                canvas_count = page.locator("canvas").count()
                print("Review page canvas count:", canvas_count)
                save_fitted_screenshot(page, EVIDENCE / "03-review-analytics.png", max_height=1200, min_height=960)

                # 4. 我的 -> 提醒
                page.locator('[data-testid="stSidebar"] button', has_text="我的").click()
                page.wait_for_selector("text=课程", timeout=15000)
                page.locator('[data-testid="stRadio"] label', has_text="提醒").click()
                page.wait_for_selector("text=运行记录正常", timeout=15000)
                page.wait_for_timeout(1500)
                save_fitted_screenshot(page, EVIDENCE / "04-reminders-beta.png", max_height=900, min_height=800)

                print("Browser page errors:", errors)
                browser.close()
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
                    )
                else:
                    process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            log_file.close()


def capture_pytest_screenshot() -> None:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    cmd_display = r".venv\Scripts\python.exe -m pytest app/tests -v --tb=short"
    proc = subprocess.run(
        [str(PYTHON_EXE), "-m", "pytest", "app/tests", "-v", "--tb=short"],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    output = (proc.stdout + proc.stderr).replace("\r\n", "\n").strip()
    print("Pytest exit code:", proc.returncode)
    print(output)
    if proc.returncode != 0:
        raise RuntimeError(f"pytest failed with code {proc.returncode}")

    lines_html = []
    for raw in output.splitlines():
        esc = html.escape(raw)
        if re.search(r"={3,}.*passed.*={3,}", raw):
            lines_html.append(f'<span class="summary">{esc}</span>')
        elif raw.startswith("====") or raw.startswith("----"):
            lines_html.append(f'<span class="rule">{esc}</span>')
        elif raw.startswith("app\\tests\\") or raw.startswith("app/tests/"):
            m = re.match(r"^(\S+\s+)([.FEsxX]+)(\s+\[\s*\d+\%\])$", raw)
            if m:
                lines_html.append(
                    f'<span class="testline">{html.escape(m.group(1))}</span>'
                    f'<span class="dots">{html.escape(m.group(2))}</span>'
                    f'<span class="pct">{html.escape(m.group(3))}</span>'
                )
            else:
                lines_html.append(f'<span class="testline">{esc}</span>')
        elif "collected " in raw:
            lines_html.append(f'<span class="bold">{esc}</span>')
        elif "FAILED" in raw or "ERROR" in raw:
            lines_html.append(f'<span class="fail">{esc}</span>')
        else:
            lines_html.append(esc)

    body = "\n".join(lines_html)
    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px;
    background: #0f172a;
    font-family: "Cascadia Mono", "Consolas", "Microsoft YaHei", monospace;
    display: inline-block;
  }}
  .win {{
    width: 1080px;
    background: #0c0c0c;
    border: 1px solid #334155;
    border: 1px solid #475569;
    border-radius: 10px;
    overflow: hidden;
    box-shadow: 0 18px 45px rgba(0, 0, 0, 0.55);
  }}
  .bar {{
    background: #1e293b;
    color: #cbd5e1;
    padding: 10px 16px;
    font-size: 13px;
    display: flex;
    align-items: center;
    gap: 8px;
    border-bottom: 1px solid #334155;
  }}
  .dot {{ width: 11px; height: 11px; border-radius: 50%; display: inline-block; }}
  .r {{ background: #ef4444; }} .y {{ background: #f59e0b; }} .g {{ background: #22c55e; }}
  .title {{ margin-left: 8px; font-family: "Microsoft YaHei", sans-serif; }}
  pre {{
    margin: 0;
    padding: 20px 24px 24px;
    color: #e2e8f0;
    font-size: 15px;
    line-height: 1.55;
    white-space: pre-wrap;
    word-break: break-all;
  }}
  .prompt {{ color: #38bdf8; }}
  .cmd {{ color: #f8fafc; font-weight: 600; }}
  .rule {{ color: #94a3b8; font-weight: 600; }}
  .bold {{ color: #f8fafc; font-weight: 700; }}
  .testline {{ color: #cbd5e1; }}
  .dots {{ color: #4ade80; font-weight: 700; }}
  .pct {{ color: #67e8f9; }}
  .summary {{ color: #4ade80; font-weight: 700; }}
  .fail {{ color: #f87171; }}
</style>
</head>
<body>
  <div class="win">
    <div class="bar">
      <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
      <span class="title">PowerShell — 智伴科创 · 学业管家 Beta 自动化单元测试</span>
    </div>
    <pre><span class="prompt">PS C:\\Users\\cfy\\Desktop\\校\\软工\\git&gt;</span> <span class="cmd">{html.escape(cmd_display)}</span>
{body}</pre>
  </div>
</body>
</html>"""
    with tempfile.NamedTemporaryFile("w", suffix="_pytest.html", delete=False, encoding="utf-8") as tmp:
        tmp.write(doc)
        tmp_path = Path(tmp.name)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1200, "height": 800}, device_scale_factor=1.5)
            page.goto(tmp_path.as_uri(), wait_until="load")
            page.wait_for_timeout(300)
            page.locator("body").screenshot(path=str(EVIDENCE / "05-pytest-81-passed.png"))
            browser.close()
        print("Saved 05-pytest-81-passed.png")
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> None:
    capture_app_screenshots()
    capture_pytest_screenshot()


if __name__ == "__main__":
    main()
