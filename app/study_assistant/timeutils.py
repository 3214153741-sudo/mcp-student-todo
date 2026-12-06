from datetime import datetime, timedelta, timezone

LOCAL_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")
UTC = timezone.utc


def local_now() -> datetime:
    return datetime.now(LOCAL_TZ)


def utc_text(value: datetime | None = None) -> str:
    value = value or local_now()
    if value.tzinfo is None:
        value = value.replace(tzinfo=LOCAL_TZ)
    return value.astimezone(UTC).isoformat(timespec="seconds")


def parse_deadline(value: str | None) -> datetime | None:
    if not value or not value.strip():
        return None
    value = value.strip()
    # A date by itself is deliberately not turned into 23:59.
    if len(value) <= 10 or ("T" not in value and " " not in value):
        raise ValueError("截止时间需包含日期和时刻，例如 2026-11-13 23:59；不明确请留空。")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("截止时间格式无效，请使用 YYYY-MM-DD HH:MM。") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=LOCAL_TZ)
    return parsed.astimezone(LOCAL_TZ)


def display_deadline(value: str | None) -> str:
    parsed = parse_deadline(value)
    return parsed.strftime("%Y-%m-%d %H:%M") if parsed else ""
