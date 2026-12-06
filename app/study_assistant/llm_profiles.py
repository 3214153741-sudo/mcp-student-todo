"""Non-secret model preferences and session-only API credentials."""
from dataclasses import replace
import json
from pathlib import Path
from urllib.parse import urlsplit

from .config import PROVIDERS, Settings, get_settings, normalize_provider, validate_ai_endpoint
from .db import connect

PROFILE_COLUMNS = "id,name,provider,model,base_url,active,options_json,test_status,tested_at,test_latency_ms,created_at,updated_at"
OPTION_DEFAULTS = {"timeout_seconds": 60, "max_output_tokens": 6000, "temperature": None,
                   "reasoning_effort": None, "json_mode": False,
                   "transcription_model": "gpt-transcribe", "anthropic_version": "2026-10-21"}


def init_profiles(path: Path):
    with connect(path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS llm_profiles (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, provider TEXT NOT NULL,
                model TEXT NOT NULL, base_url TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 0,
                options_json TEXT NOT NULL, test_status TEXT NOT NULL DEFAULT 'untested',
                tested_at TEXT, test_latency_ms INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE UNIQUE INDEX IF NOT EXISTS one_active_profile_per_provider
                ON llm_profiles(provider) WHERE active=1;
        """)
        # Secrets from the previous implementation are removed, not migrated.
        columns = {row[1] for row in conn.execute("PRAGMA table_info(llm_profiles)")}
        if "key_cipher" in columns:
            conn.execute("ALTER TABLE llm_profiles DROP COLUMN key_cipher")


def _metadata(row) -> dict:
    data = dict(row)
    data["options"] = json.loads(data.pop("options_json"))
    return data


def list_profiles(path: Path, provider: str | None = None) -> list[dict]:
    with connect(path) as conn:
        where, values = (" WHERE provider=?", (normalize_provider(provider),)) if provider else ("", ())
        return [_metadata(row) for row in conn.execute(
            f"SELECT {PROFILE_COLUMNS} FROM llm_profiles" + where + " ORDER BY active DESC,updated_at DESC,id DESC", values)]


def get_profile(path: Path, profile_id: int) -> dict:
    with connect(path) as conn:
        row = conn.execute(f"SELECT {PROFILE_COLUMNS} FROM llm_profiles WHERE id=?", (profile_id,)).fetchone()
    if not row:
        raise ValueError("此配置已不存在，请刷新页面。")
    return _metadata(row)


def validate_options(data: dict | None) -> dict:
    data = data or {}
    if not isinstance(data, dict) or set(data) - set(OPTION_DEFAULTS):
        raise ValueError("包含不支持的配置参数。")
    result = dict(OPTION_DEFAULTS, **data)
    for key, lower, upper in (("timeout_seconds", 10, 180), ("max_output_tokens", 128, 16000)):
        if type(result[key]) is not int or not lower <= result[key] <= upper:
            raise ValueError("超时或输出长度超出允许范围。")
    temperature = result["temperature"]
    if temperature is not None and (type(temperature) not in {int, float} or not 0 <= temperature <= 2):
        raise ValueError("温度需在0–2之间。")
    if result["reasoning_effort"] not in {None, "low", "medium", "high"} or type(result["json_mode"]) is not bool:
        raise ValueError("推理强度或 JSON 模式配置无效。")
    for key in ("transcription_model", "anthropic_version"):
        if not isinstance(result[key], str) or not result[key].strip() or len(result[key]) > 100:
            raise ValueError("转写模型或 API 版本配置无效。")
        result[key] = result[key].strip()
    return result


def validate_profile(data: dict) -> dict:
    result = {}
    for key, label, limit in (("name", "配置名称", 100), ("model", "模型名称", 150), ("base_url", "Base URL", 500)):
        value = data.get(key, "")
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise ValueError(f"请填写有效的{label}。")
        result[key] = value.strip()
    result["provider"] = normalize_provider(data.get("provider", ""))
    result["base_url"] = result["base_url"].rstrip("/")
    validate_ai_endpoint(result["base_url"])
    if urlsplit(result["base_url"]).path.rstrip("/").endswith(("/chat/completions", "/messages", "/models", "/audio/transcriptions")):
        raise ValueError("请填写基础地址，不要包含 /chat/completions、/messages 或 /models 等接口路径。")
    result["options"] = validate_options(data.get("options"))
    return result


def draft_settings(path: Path, data: dict, api_key: str, profile_id: int | None = None) -> Settings:
    data = validate_profile(data)
    api_key = api_key.strip()
    if not api_key:
        raise ValueError("请先填写 API Key。Key 仅用于本次运行，不会保存到项目目录。")
    if len(api_key) > 4096 or any(character.isspace() for character in api_key):
        raise ValueError("API Key 不应包含空格或换行，且不能超过4096字符。")
    return replace(get_settings(data["provider"]), data_dir=path.parent, api_key=api_key,
                   base_url=data["base_url"], model=data["model"], profile_id=profile_id,
                   profile_name=data["name"], **data["options"])


def save_profile(path: Path, data: dict, api_key: str, *, profile_id: int | None = None,
                 active: bool = True) -> int:
    # api_key remains an argument only to preserve the internal API; never persist it.
    data = validate_profile(data)
    draft_settings(path, data, api_key, profile_id)
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with connect(path) as conn:
        if active:
            conn.execute("UPDATE llm_profiles SET active=0 WHERE provider=?", (data["provider"],))
        params = (data["name"], data["provider"], data["model"], data["base_url"],
                  int(active), json.dumps(data["options"]), stamp)
        if profile_id is None:
            cursor = conn.execute("""INSERT INTO llm_profiles
                (name,provider,model,base_url,active,options_json,updated_at,created_at)
                VALUES (?,?,?,?,?,?,?,?)""", params + (stamp,))
            profile_id = cursor.lastrowid
        else:
            cursor = conn.execute("""UPDATE llm_profiles SET name=?,provider=?,model=?,base_url=?,
                active=?,options_json=?,updated_at=?,test_status='untested',tested_at=NULL,test_latency_ms=NULL WHERE id=?""", params + (profile_id,))
            if not cursor.rowcount:
                raise ValueError("此配置已不存在，请刷新页面。")
    return profile_id


def activate_profile(path: Path, profile_id: int):
    with connect(path) as conn:
        profile = get_profile(path, profile_id)
        conn.execute("UPDATE llm_profiles SET active=0 WHERE provider=?", (profile["provider"],))
        conn.execute("UPDATE llm_profiles SET active=1 WHERE id=?", (profile_id,))


def delete_profile(path: Path, profile_id: int):
    with connect(path) as conn:
        conn.execute("DELETE FROM llm_profiles WHERE id=?", (profile_id,))


def resolve_settings(provider: str | None = None, profile_id: int | None = None) -> Settings:
    environment = get_settings(provider)
    init_profiles(environment.db_path)
    profiles = list_profiles(environment.db_path, provider) if provider else list_profiles(environment.db_path)
    active = [item for item in profiles if item["active"]]
    profile = next((item for item in profiles if item["id"] == profile_id), None)
    profile = profile or (max(active, key=lambda item: (item["updated_at"], item["id"])) if active else None)
    if profile is None:
        return environment
    environment = get_settings(profile["provider"])
    # Never load a saved key. The UI explicitly injects the current session key.
    return replace(environment, base_url=profile["base_url"], model=profile["model"],
                   profile_id=profile["id"], profile_name=profile["name"], **profile["options"])
