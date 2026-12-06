"""Start the desktop app, browser page and optional reminder worker."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import webbrowser

from study_assistant.config import ROOT
from study_assistant.plugin_import import start_receiver


def stop_child(child):
    if child is None or child.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=False)
    else:
        child.terminate()
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()


def free_port(host, port):
    with socket.socket() as probe:
        try:
            probe.bind((host, port))
            return True
        except OSError:
            return False


def main():
    host = os.getenv("STUDY_HOST", "127.0.0.1")
    port = int(os.getenv("STUDY_PORT", "8501"))
    receiver_port = int(os.getenv("STUDY_RECEIVER_PORT", "8765"))
    if not free_port(host, port):
        print(f"端口 {port} 已被占用。如已启动，请直接打开 http://localhost:{port}")
        return 1
    receiver, _token = start_receiver(ROOT / "data" / "study.db", receiver_port)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    worker = subprocess.Popen([sys.executable, str(ROOT / "reminder_worker.py")], cwd=ROOT, creationflags=flags)
    ui = None
    try:
        ui = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", host, "--server.port", str(port), "--server.headless", "true"], cwd=ROOT)
        url = f"http://localhost:{port}"
        print(f"学业管家：{url}\n关闭此窗口即可退出。", flush=True)
        def open_browser():
            time.sleep(2)
            webbrowser.open(url)
        threading.Thread(target=open_browser, daemon=True).start()
        while ui.poll() is None:
            if worker.poll() is not None:
                print("提醒服务已停止；任务仍可正常使用。", flush=True)
                break
            try:
                ui.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        return ui.returncode or 0
    except KeyboardInterrupt:
        return 0
    finally:
        receiver.shutdown()
        receiver.server_close()
        for child in (ui, worker):
            stop_child(child)


if __name__ == "__main__":
    raise SystemExit(main())
