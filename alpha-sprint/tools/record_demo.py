"""Record a natural, human-paced ~2.5 min live demo video of the real 学业管家 app.

Improvements:
- Pre-warms Streamlit before recording and trims any initial skeleton frames so
  frame 00:00 opens directly on the rendered 待办看板.
- Smooth mouse movement with a subtle visible pointer & click ripple so viewers
  can follow every interaction naturally.
- Human-like typing cadence, balanced pacing (no rushed cuts, no dead air).
- Full real end-to-end chain: DeepSeek API (via DEMO_DEEPSEEK_API_KEY env var),
  real plugin_import receiver, real wechat_bridge receiver, task edit/complete,
  calendar date filtering, search, courses & reminders.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import random
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
OUT_DIR = ROOT / "alpha-sprint" / "evidence"
sys.path.insert(0, str(APP))

from http.server import ThreadingHTTPServer
from study_assistant import db as dbmod
from study_assistant.plugin_import import start_receiver
from study_assistant.wechat import init_wechat
from wechat_bridge import handler as wechat_handler

CURSOR_JS = """
(() => {
  if (window.__demoCursorInstalled) return;
  window.__demoCursorInstalled = true;
  const install = () => {
    const host = document.body || document.documentElement;
    if (!host) return;
    if (document.getElementById('__demo_cursor')) return;
    const cursor = document.createElement('div');
    cursor.id = '__demo_cursor';
    Object.assign(cursor.style, {
      position: 'fixed', top: '-40px', left: '-40px', width: '18px', height: '18px',
      borderRadius: '50%', background: 'rgba(15, 118, 110, 0.28)',
      border: '2px solid #0f766e', pointerEvents: 'none', zIndex: '2147483647',
      transform: 'translate(-50%, -50%)', transition: 'transform 0.08s ease'
    });
    host.appendChild(cursor);
    document.addEventListener('mousemove', e => {
      cursor.style.left = e.clientX + 'px';
      cursor.style.top = e.clientY + 'px';
    }, true);
    document.addEventListener('mousedown', e => {
      cursor.style.transform = 'translate(-50%, -50%) scale(0.75)';
      const ring = document.createElement('div');
      Object.assign(ring.style, {
        position: 'fixed', left: e.clientX + 'px', top: e.clientY + 'px',
        width: '12px', height: '12px', borderRadius: '50%',
        border: '2px solid #0f766e', pointerEvents: 'none', zIndex: '2147483646',
        transform: 'translate(-50%, -50%)', opacity: '0.85',
        transition: 'all 0.42s ease-out'
      });
      host.appendChild(ring);
      requestAnimationFrame(() => {
        ring.style.width = '42px';
        ring.style.height = '42px';
        ring.style.opacity = '0';
      });
      setTimeout(() => ring.remove(), 460);
    }, true);
    document.addEventListener('mouseup', () => {
      cursor.style.transform = 'translate(-50%, -50%) scale(1)';
    }, true);
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', install, { once: true });
  } else {
    install();
  }
})();
"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def find_ffmpeg() -> Path | None:
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    if not base.exists():
        return None
    for pattern in ("ffmpeg-*/ffmpeg-win64.exe", "ffmpeg-*/ffmpeg.exe"):
        for exe in base.glob(pattern):
            return exe
    return None


def post_json(url: str, payload: dict, headers: dict[str, str]) -> int:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status


def pause(page, ms: int) -> None:
    page.wait_for_timeout(ms)


def human_move_and_click(page, locator, pre_pause: int = 350, post_pause: int = 650) -> None:
    locator.scroll_into_view_if_needed()
    box = locator.bounding_box()
    if box:
        tx = box["x"] + box["width"] * random.uniform(0.35, 0.65)
        ty = box["y"] + box["height"] * random.uniform(0.35, 0.65)
        page.mouse.move(tx, ty, steps=random.randint(14, 22))
        pause(page, pre_pause)
        page.mouse.click(tx, ty)
    else:
        locator.click()
    pause(page, post_pause)


def human_hover(page, locator, dwell_ms: int = 900) -> None:
    locator.scroll_into_view_if_needed()
    box = locator.bounding_box()
    if box:
        tx = box["x"] + box["width"] * 0.5
        ty = box["y"] + box["height"] * 0.5
        page.mouse.move(tx, ty, steps=16)
        pause(page, dwell_ms)


def human_type(page, locator, text: str, delay_ms: int = 48, press_enter: bool = False) -> None:
    human_move_and_click(page, locator, pre_pause=250, post_pause=250)
    locator.fill("")
    locator.type(text, delay=delay_ms)
    if press_enter:
        pause(page, 250)
        locator.press("Enter")
    pause(page, 500)


def smooth_scroll(page, target_y: int, dwell_ms: int = 1200) -> None:
    page.evaluate(f"window.scrollTo({{top: {target_y}, behavior: 'smooth'}})")
    pause(page, dwell_ms)


def main() -> None:
    api_key = os.environ.get("DEMO_DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing DEMO_DEEPSEEK_API_KEY environment variable.")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app_port = free_port()
    plugin_port = free_port()
    wechat_port = free_port()

    env = os.environ.copy()
    env.update({
        "STUDY_HOST": "127.0.0.1",
        "STUDY_PORT": str(app_port),
        "STUDY_RECEIVER_PORT": str(plugin_port),
        "SMTP_ENABLED": "false",
        "BROWSER": "none",
        "PYTHONUTF8": "1",
    })
    for k in ("DASHSCOPE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY", "DEMO_DEEPSEEK_API_KEY"):
        env.pop(k, None)

    with tempfile.TemporaryDirectory(prefix="alpha-demo-video-", dir=ROOT) as tmp:
        tmp_path = Path(tmp)
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = data_dir / "study.db"
        env["STUDY_DATA_DIR"] = str(data_dir)

        dbmod.init_db(db_path)
        init_wechat(db_path)
        c1 = dbmod.save_course(db_path, {
            "name": "软件工程",
            "assessment": "平时 30% + 团队项目 40% + 期末 30%",
            "exam_scope": "需求分析、概要设计、敏捷冲刺与软件测试",
        })
        c2 = dbmod.save_course(db_path, {
            "name": "操作系统",
            "assessment": "实验 40% + 期末 60%",
            "exam_scope": "进程调度、虚拟内存、文件系统",
        })
        dbmod.save_task(db_path, {
            "title": "软件工程 Alpha 冲刺答辩准备",
            "kind": "作业",
            "course_id": c1,
            "due_at": "2026-12-08 18:00",
            "notes": "准备答辩 PPT、燃尽图与现场演示",
        })
        dbmod.save_task(db_path, {
            "title": "操作系统实验三：银行家算法（逾期提醒示例）",
            "kind": "作业",
            "course_id": c2,
            "due_at": "2026-12-04 22:00",
            "notes": "检查死锁避免边界用例",
        })

        plugin_server, plugin_token = start_receiver(db_path, plugin_port)
        wx_token = secrets.token_urlsafe(24)
        wx_server = ThreadingHTTPServer(("127.0.0.1", wechat_port), wechat_handler(db_path, wx_token))
        threading.Thread(target=wx_server.serve_forever, daemon=True).start()

        cmd = [
            str(ROOT / ".venv" / "Scripts" / "python.exe"),
            "-m", "streamlit", "run", "app.py",
            "--server.address", "127.0.0.1",
            "--server.port", str(app_port),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
        ]
        proc = subprocess.Popen(
            cmd, cwd=APP, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )

        raw_video_path: Path | None = None
        trim_offset = 0.0
        try:
            healthy = False
            for _ in range(80):
                if proc.poll() is not None:
                    break
                try:
                    if urllib.request.urlopen(f"http://127.0.0.1:{app_port}/_stcore/health", timeout=1).status == 200:
                        healthy = True
                        break
                except OSError:
                    time.sleep(0.25)
            if not healthy:
                raise RuntimeError("Streamlit failed to start:\n" + (proc.stdout.read() if proc.stdout else ""))

            video_dir = tmp_path / "video"
            video_dir.mkdir(exist_ok=True)

            with sync_playwright() as p:
                browser = p.chromium.launch(channel="msedge", headless=True)

                # Warm up Streamlit once (no video) so static assets & first session are hot
                print("[0/7] Pre-warming Streamlit...")
                warm_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                warm_page = warm_ctx.new_page()
                warm_page.goto(f"http://127.0.0.1:{app_port}", wait_until="domcontentloaded", timeout=45000)
                warm_page.get_by_text("软件工程 Alpha 冲刺答辩准备").first.wait_for(state="visible", timeout=30000)
                warm_ctx.close()

                # Start actual recording context
                t_rec_start = time.monotonic()
                context = browser.new_context(
                    viewport={"width": 1280, "height": 800},
                    record_video_dir=str(video_dir),
                    record_video_size={"width": 1280, "height": 800},
                )
                context.add_init_script(CURSOR_JS)
                page = context.new_page()
                errors: list[str] = []
                page.on("pageerror", lambda e: errors.append(str(e)))

                # 1. Home dashboard (待办)
                print("[1/7] Opening 待办看板...")
                page.goto(f"http://127.0.0.1:{app_port}", wait_until="domcontentloaded", timeout=45000)
                page.get_by_text("软件工程 Alpha 冲刺答辩准备").first.wait_for(state="visible", timeout=30000)
                pause(page, 600)
                trim_offset = max(0.0, time.monotonic() - t_rec_start - 0.2)
                print(f"UI ready at +{trim_offset:.2f}s (will trim initial load)")

                # Glance around dashboard naturally
                page.mouse.move(420, 210, steps=16)
                pause(page, 1800)
                human_hover(page, page.get_by_role("button", name="8 日").first, dwell_ms=1100)
                smooth_scroll(page, 420, dwell_ms=2000)
                smooth_scroll(page, 0, dwell_ms=1100)

                # 2. Configure DeepSeek model (我的 -> 模型)
                print("[2/7] Configuring DeepSeek model...")
                human_move_and_click(page, page.get_by_text("我的", exact=True).first, post_pause=1200)
                human_move_and_click(page, page.get_by_text("模型", exact=True).first, post_pause=1100)
                page.get_by_text("获取模型列表").first.wait_for(state="visible", timeout=15000)

                # Switch provider to DeepSeek
                human_move_and_click(page, page.locator("div[data-testid='stSelectbox']").first, post_pause=700)
                human_move_and_click(page, page.get_by_text("DeepSeek", exact=False).last, post_pause=1100)

                # Mask API key BEFORE typing
                human_move_and_click(page, page.get_by_text("隐藏 API Key").first, post_pause=600)
                human_type(page, page.get_by_role("textbox", name="API Key"), api_key, delay_ms=26, press_enter=True)
                pause(page, 600)

                # Fetch models & pick deepseek-flash
                human_move_and_click(page, page.get_by_role("button", name="获取模型列表"), post_pause=2400)
                human_move_and_click(page, page.locator("div[data-testid='stSelectbox']").nth(1), post_pause=800)
                page.get_by_text("deepseek-flash", exact=True).last.wait_for(state="visible", timeout=15000)
                human_move_and_click(page, page.get_by_text("deepseek-flash", exact=True).last, post_pause=900)

                # Test real connection & save
                human_move_and_click(page, page.get_by_role("button", name="测试连接"), post_pause=400)
                page.get_by_text("连接正常").first.wait_for(state="visible", timeout=25000)
                pause(page, 1800)
                human_move_and_click(page, page.get_by_role("button", name="使用此配置"), post_pause=400)
                page.get_by_text("配置已使用").first.wait_for(state="visible", timeout=15000)
                pause(page, 1600)

                # 3. Course Platform Plugin Import (real HTTP receiver -> DeepSeek AI -> review & save)
                print("[3/7] Real plugin HTTP import + AI extraction...")
                status_plugin = post_json(
                    f"http://127.0.0.1:{plugin_port}/extension/import",
                    {
                        "url": "https://mooc1.chaoxing.com/work/list?courseId=202601",
                        "title": "计算机网络 - 作业与测验",
                        "text": "计算机网络 第五章 路由协议实验报告 截止时间 2026-12-11 23:59；期末随堂小测 2026-12-14 10:00 实验楼302",
                        "elements": [
                            {"kind": "assignment", "text": "计算机网络 第五章 路由协议实验报告 | 截止：2026-12-11 23:59 | 提交PDF至学习通", "link": "https://mooc1.chaoxing.com/work/101"},
                            {"kind": "exam", "text": "计算机网络 期末随堂小测 | 时间：2026-12-14 10:00 | 地点：实验楼302", "link": "https://mooc1.chaoxing.com/exam/202"},
                        ],
                    },
                    {"X-Study-Token": plugin_token},
                )
                print("Plugin receiver HTTP status:", status_plugin)

                human_move_and_click(page, page.get_by_text("导入", exact=True).first, post_pause=1200)
                page.get_by_text("AI 整理为任务").first.wait_for(state="visible", timeout=15000)
                pause(page, 1400)

                human_move_and_click(page, page.get_by_role("button", name="AI 整理为任务").first, post_pause=500)
                page.get_by_text("核对并保存").first.wait_for(state="visible", timeout=45000)
                pause(page, 1200)
                smooth_scroll(page, 460, dwell_ms=2200)
                smooth_scroll(page, 820, dwell_ms=1600)
                human_move_and_click(page, page.get_by_role("button", name="保存选中内容"), post_pause=500)
                page.get_by_text("已保存").first.wait_for(state="visible", timeout=15000)
                pause(page, 1600)
                smooth_scroll(page, 0, dwell_ms=800)

                # 4. Manual AI Extraction (手动添加 -> 拟人输入通知 -> DeepSeek 实时提取 -> 核对保存)
                print("[4/7] Manual AI extraction...")
                human_move_and_click(page, page.get_by_text("手动添加", exact=True).first, post_pause=1000)
                human_type(
                    page,
                    page.get_by_label("通知文字"),
                    "各位同学注意：操作系统第四次大作业《虚拟内存页面置换实验》截止时间定在 2026-12-13 22:00，请提交实验报告和源码压缩包。",
                    delay_ms=42,
                )
                pause(page, 900)
                human_move_and_click(page, page.get_by_role("button", name="提取任务"), post_pause=500)
                page.get_by_text("核对并保存").first.wait_for(state="visible", timeout=45000)
                pause(page, 1200)
                smooth_scroll(page, 480, dwell_ms=2000)
                human_move_and_click(page, page.get_by_role("button", name="保存选中内容"), post_pause=500)
                page.get_by_text("已保存").first.wait_for(state="visible", timeout=15000)
                pause(page, 1600)
                smooth_scroll(page, 0, dwell_ms=800)

                # 5. Real WeChat Bridge Notification (订阅群聊 -> HTTP 201 推送 & 204 去重 -> 载入 -> DeepSeek 提取 -> 保存)
                print("[5/7] WeChat bridge subscription + HTTP push + AI extraction...")
                human_move_and_click(page, page.get_by_text("微信通知", exact=True).first, post_pause=1100)
                page.get_by_label("订阅群名或私聊备注").wait_for(state="visible", timeout=15000)

                human_type(page, page.get_by_label("订阅群名或私聊备注"), "24计科7-8班软件工程通知群", delay_ms=55)
                human_move_and_click(page, page.get_by_role("button", name="订阅会话"), post_pause=1200)

                wx_payload = {
                    "chat": "24计科7-8班软件工程通知群",
                    "body": "【助教通知】请各组在 2026-12-10 20:00 前提交 Alpha 阶段 3 分钟 Vlog 链接与冲刺总结博客。",
                    "timestamp": int(time.time()),
                }
                wx_status = post_json(f"http://127.0.0.1:{wechat_port}/wechat", wx_payload, {"Authorization": f"Bearer {wx_token}"})
                wx_dup = post_json(f"http://127.0.0.1:{wechat_port}/wechat", wx_payload, {"Authorization": f"Bearer {wx_token}"})
                print(f"WeChat bridge HTTP status: {wx_status}, duplicate: {wx_dup}")

                page.get_by_role("button", name="载入这条通知").wait_for(state="visible", timeout=15000)
                pause(page, 1500)
                human_move_and_click(page, page.get_by_role("button", name="载入这条通知"), post_pause=1100)

                # Re-select 微信通知 tab after full rerun
                human_move_and_click(page, page.get_by_text("微信通知", exact=True).first, post_pause=1000)
                page.get_by_text("核对后发送的通知正文").first.wait_for(state="visible", timeout=15000)
                smooth_scroll(page, 340, dwell_ms=1400)

                human_move_and_click(page, page.get_by_role("button", name="发送至 DeepSeek 并提取"), post_pause=500)
                page.get_by_text("核对并保存").first.wait_for(state="visible", timeout=45000)
                pause(page, 1200)
                smooth_scroll(page, 720, dwell_ms=2000)
                human_move_and_click(page, page.get_by_role("button", name="保存选中内容"), post_pause=500)
                page.get_by_text("已保存").first.wait_for(state="visible", timeout=15000)
                pause(page, 1500)

                # 6. Return to 待办看板: calendar hover & filter, complete task, search filter
                print("[6/7] 待办看板联动、日期筛选、完成与搜索...")
                human_move_and_click(page, page.get_by_text("待办", exact=True).first, post_pause=1400)
                page.get_by_text("未完成").first.wait_for(state="visible", timeout=15000)
                pause(page, 1600)

                # Hover and click 11 日 on calendar
                human_hover(page, page.get_by_role("button", name="11 日").first, dwell_ms=1200)
                human_move_and_click(page, page.get_by_role("button", name="11 日").first, post_pause=1200)
                smooth_scroll(page, 420, dwell_ms=1800)
                smooth_scroll(page, 0, dwell_ms=800)
                human_move_and_click(page, page.get_by_role("button", name="11 日").first, post_pause=1200)

                # Scroll to task list: demonstrate Edit / Reschedule + Mark Complete
                smooth_scroll(page, 500, dwell_ms=1600)
                human_move_and_click(page, page.get_by_role("button", name="编辑").first, post_pause=1200)
                smooth_scroll(page, 950, dwell_ms=1500)
                human_move_and_click(page, page.get_by_role("button", name="保存任务"), post_pause=1400)
                smooth_scroll(page, 500, dwell_ms=1200)
                human_move_and_click(page, page.get_by_role("button", name="完成").first, post_pause=1600)

                # Search filter
                smooth_scroll(page, 0, dwell_ms=900)
                human_type(page, page.get_by_placeholder("搜索"), "计算机网络", delay_ms=90, press_enter=True)
                pause(page, 1200)
                smooth_scroll(page, 420, dwell_ms=1800)
                smooth_scroll(page, 0, dwell_ms=800)
                search = page.get_by_placeholder("搜索")
                human_move_and_click(page, search, post_pause=300)
                search.fill("")
                search.press("Enter")
                pause(page, 1000)

                # 7. Courses & Reminders (我的 -> 课程 / 提醒)
                print("[7/7] 我的 -> 课程 & 提醒...")
                human_move_and_click(page, page.get_by_text("我的", exact=True).first, post_pause=1400)
                human_move_and_click(page, page.get_by_text("软件工程", exact=False).first, post_pause=1800)
                smooth_scroll(page, 260, dwell_ms=1400)
                smooth_scroll(page, 0, dwell_ms=700)
                human_move_and_click(page, page.get_by_text("提醒", exact=True).first, post_pause=1800)

                print("Browser page errors:", errors)
                raw_video_path = Path(page.video.path())
                context.close()
                browser.close()

            webm_out = OUT_DIR / "智伴科创-学业管家-完整功能演示.webm"
            ffmpeg = find_ffmpeg()
            if ffmpeg and trim_offset > 0.4:
                # Re-encode with libvpx-vp9 from trim_offset so frame 00:00 is crisp & instant
                print(f"Trimming initial {trim_offset:.2f}s via ffmpeg...")
                res = subprocess.run(
                    [
                        str(ffmpeg), "-y",
                        "-ss", f"{trim_offset:.2f}",
                        "-i", str(raw_video_path),
                        "-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0",
                        "-pix_fmt", "yuv420p",
                        str(webm_out),
                    ],
                    capture_output=True, text=True, errors="replace",
                )
                if res.returncode != 0:
                    print("FFmpeg re-encode failed, falling back to stream copy:", res.stderr[-250:])
                    shutil.copy2(raw_video_path, webm_out)
            else:
                shutil.copy2(raw_video_path, webm_out)

            print("Saved WebM:", webm_out, webm_out.stat().st_size, "bytes")
            if ffmpeg:
                probe = subprocess.run([str(ffmpeg), "-i", str(webm_out)], capture_output=True, text=True, errors="replace")
                for ln in probe.stderr.splitlines():
                    if "Duration" in ln or "Video:" in ln:
                        print("Output:", ln.strip())
        finally:
            plugin_server.shutdown()
            plugin_server.server_close()
            wx_server.shutdown()
            wx_server.server_close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    main()
