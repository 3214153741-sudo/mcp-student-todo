"""Run the real app with a temporary database and capture its initial page.

From the repository root: .venv/Scripts/python.exe alpha-sprint/tools/smoke_ui.py
The local server and headless browser are closed by this script. No real API,
mail service, WeChat service or existing application database is used.
"""
from __future__ import annotations

import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
EVIDENCE = ROOT / "alpha-sprint" / "evidence"


def main() -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({"STUDY_HOST": "127.0.0.1", "SMTP_ENABLED": "false", "BROWSER": "none", "PYTHONUTF8": "1"})
    for key in ("DASHSCOPE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        env.pop(key, None)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="alpha-smoke-", dir=ROOT) as temp:
        env["STUDY_DATA_DIR"] = str(Path(temp) / "data")
        command = [
            str(ROOT / ".venv" / "Scripts" / "python.exe"),
            "-m", "streamlit", "run", "app.py",
            "--server.address", "127.0.0.1",
            "--server.port", str(port),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
        ]
        process = subprocess.Popen(
            command, cwd=APP, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        try:
            healthy = False
            for _ in range(80):
                if process.poll() is not None:
                    break
                try:
                    response = urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/_stcore/health", timeout=1,
                    )
                    if response.status == 200:
                        healthy = True
                        break
                except OSError:
                    time.sleep(0.25)
            if not healthy:
                raise RuntimeError(f"Streamlit did not start:\n{process.stdout.read()}")
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="msedge", headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 960})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{port}", wait_until="networkidle", timeout=45000)
                page.wait_for_timeout(1200)
                print("Streamlit health: OK")
                print("Page title:", page.title())
                print("Browser errors:", errors)
                print("Visible text:\n", page.locator("body").inner_text()[:3200])
                print("Buttons:", page.get_by_role("button").all_inner_texts()[:30])
                print("Inputs:", page.locator("input").evaluate_all(
                    '(elements) => elements.map(element => ({label: element.getAttribute("aria-label"), type: element.type, placeholder: element.placeholder}))'
                ))
                page.screenshot(path=str(EVIDENCE / "runtime-baseline.png"), full_page=True)
                browser.close()
            print("Screenshot:", EVIDENCE / "runtime-baseline.png")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            print("Local server stopped.")


if __name__ == "__main__":
    main()
