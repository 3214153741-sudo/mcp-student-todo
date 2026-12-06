from pathlib import Path

folder = Path(__file__).resolve().parent
layout = (folder / "layout.html").read_text(encoding="utf-8-sig")
script = (folder / "app.js").read_text(encoding="utf-8-sig")
assert layout.count("/* APP_SCRIPT */") == 1
target = folder.parent / "学业管家_墨刀互动版.html"
target.write_bytes(layout.replace("/* APP_SCRIPT */", script).encode("utf-8"))
print(target)