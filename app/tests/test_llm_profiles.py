import sqlite3

import pytest

from study_assistant.llm_profiles import (
    draft_settings, get_profile, init_profiles, list_profiles, save_profile,
)


@pytest.fixture
def profile_db(tmp_path):
    path = tmp_path / "study.db"
    init_profiles(path)
    return path


def data(provider="deepseek"):
    return {"provider": provider, "name": "默认", "model": "deepseek-flash", "base_url": "https://api.deepseek.com"}


def test_preferences_saved_without_key(profile_db):
    profile_id = save_profile(profile_db, data(), "session-secret")
    profile = get_profile(profile_db, profile_id)
    assert profile["model"] == "deepseek-flash"
    assert "key_cipher" not in profile
    with sqlite3.connect(profile_db) as conn:
        assert "key_cipher" not in {row[1] for row in conn.execute("PRAGMA table_info(llm_profiles)")}
        assert b"session-secret" not in conn.execute("SELECT sql FROM sqlite_master").fetchone()[0].encode()


def test_key_is_required_for_session(profile_db):
    with pytest.raises(ValueError, match="API Key"):
        draft_settings(profile_db, data(), "")
    settings = draft_settings(profile_db, data(), "temporary")
    assert settings.api_key == "temporary"


def test_legacy_secret_column_removed(profile_db):
    with sqlite3.connect(profile_db) as conn:
        conn.execute("ALTER TABLE llm_profiles ADD COLUMN key_cipher BLOB")
        conn.execute("UPDATE llm_profiles SET key_cipher=?", (b"legacy-secret",))
    init_profiles(profile_db)
    with sqlite3.connect(profile_db) as conn:
        assert "key_cipher" not in {row[1] for row in conn.execute("PRAGMA table_info(llm_profiles)")}


def test_multiple_providers_preferences(profile_db):
    save_profile(profile_db, data(), "temporary")
    save_profile(profile_db, data("qwen"), "temporary")
    assert len(list_profiles(profile_db)) == 2
