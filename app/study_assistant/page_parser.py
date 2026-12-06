"""Conservative local extraction for course pages; AI is only a fallback."""
import re

DATE = re.compile(r"(20\d{2}[年./-]\s*\d{1,2}[月./-]\s*\d{1,2}日?(?:\s*(?:上午|下午|晚上)?\s*\d{1,2}[:点时]\s*\d{0,2}分?)?)")
NOISE = re.compile(r"^(?:作业|考试|通知|课程|任务|详情|返回|查看更多|共\s*\d+\s*项|第\s*\d+\s*章|状态|操作|截止时间?|开始时间?|结束时间?|发布时间?|未提交|已提交|已完成|待完成|待批阅|已批阅|未开始|进行中|已结束|查看|提交|进入|待办|全部)$")


def normalize_date(value: str) -> str:
    value = value.strip().replace("年", "-").replace("月", "-").replace("日", " ").replace("/", "-").replace(".", "-")
    match = re.search(r"(20\d{2})-\s*(\d{1,2})-\s*(\d{1,2})(?:\s*(上午|下午|晚上)?\s*(\d{1,2})[:点时]\s*(\d{0,2}))?", value)
    if not match:
        return ""
    year, month, day, period, hour, minute = match.groups()
    if hour is None:
        return ""
    hour = int(hour)
    if period in {"下午", "晚上"} and hour < 12:
        hour += 12
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d} {hour:02d}:{int(minute or 0):02d}"


def _field(lines: list[str], names: tuple[str, ...]) -> str:
    for line in lines:
        for name in names:
            match = re.match(rf"^(?:{name})\s*[：:]\s*(.+)$", line)
            if match:
                return match.group(1).strip()[:100]
    return ""


def parse_page(text: str, page_title: str = "") -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    tasks, seen = [], set()
    for index, line in enumerate(lines):
        date_match = DATE.search(line)
        if not date_match or not re.search(r"截止|结束|提交|考试|作业|时间", line):
            continue
        due = normalize_date(date_match.group())
        if not due:
            continue
        nearby = lines[max(0, index - 5):min(len(lines), index + 3)]
        title = _field(nearby, ("作业名称", "考试名称", "任务名称", "标题", "名称"))
        if not title:
            title = next((candidate for candidate in reversed(lines[max(0, index - 4):index])
                          if 2 <= len(candidate) <= 150 and not NOISE.match(candidate)
                          and not DATE.search(candidate) and not re.match(r"^(?:课程|任课教师|老师|学校)", candidate)), "")
        if not title:
            continue
        title = re.sub(r"^(?:作业|考试)\s*[：:]\s*", "", title)[:200]
        course = _field(nearby, ("课程名称", "所属课程", "课程"))
        if not course:
            course = next((re.sub(r"^课程\s*[：:]\s*", "", candidate) for candidate in reversed(nearby)
                           if re.match(r"^课程\s*[：:]", candidate)), "")[:100]
        identity = (title, course, due)
        if identity in seen:
            continue
        seen.add(identity)
        status = "已完成" if any(re.search(r"已提交|已完成|已批阅", candidate) for candidate in nearby) else "待办"
        tasks.append({"title": title, "course": course, "kind": "考试" if "考试" in line + title else "作业",
                      "status": status, "due_at": due, "notes": "", "source_quote": line[:2000],
                      "needs_review": False, "selected": True})
    warnings = [] if tasks else ["未能可靠识别页面中的任务字段，可使用 AI 提取，或手动添加。"]
    return {"tasks": tasks, "courses": [], "warnings": warnings}
