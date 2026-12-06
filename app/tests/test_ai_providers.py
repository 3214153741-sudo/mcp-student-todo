from datetime import datetime
from io import BytesIO
import json
import wave

from PIL import Image
import pytest
import requests

from study_assistant.config import PROVIDERS, Settings, get_settings
from study_assistant.ai_clients import fetch_models, test_connection as check_connection
from study_assistant.extraction import ExtractionError, extract_with_ai, prepare_attachment
from study_assistant.timeutils import LOCAL_TZ

REFERENCE = datetime(2026, 11, 7, 10, tzinfo=LOCAL_TZ)
TASK_JSON = json.dumps({"tasks": [{"title": "提交报告", "due_at": "2026-11-13 18:00",
                                  "source_quote": "11月13日18:00提交报告"}]}, ensure_ascii=False)


class HTTPResponse:
    def __init__(self, *, body=None, lines=None, status=200):
        self.status_code = status
        self.body = body
        self.lines = lines or []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_lines(self, **kwargs):
        yield from self.lines

    def iter_content(self, chunk_size):
        body = json.dumps(self.body, ensure_ascii=False).encode("utf-8")
        for index in range(0, len(body), chunk_size):
            yield body[index:index + chunk_size]


def chat_response(reason="stop"):
    return HTTPResponse(lines=[
        "data: " + json.dumps({"choices": [{"delta": {"reasoning_content": "irrelevant"}, "finish_reason": None}]}),
        "data: " + json.dumps({"choices": [{"delta": {"content": TASK_JSON}, "finish_reason": reason}]}),
        "data: [DONE]",
    ])


def reply_for(provider):
    if provider == "claude":
        return HTTPResponse(body={"content": [{"type": "thinking", "thinking": "ignored"}, {"type": "text", "text": TASK_JSON}], "stop_reason": "end_turn"})
    return chat_response()


def extract(settings, attachment=None):
    return extract_with_ai(settings, text="11月13日18:00提交报告", attachment=attachment,
                           source_type="个人备忘", reference_at=REFERENCE)


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_each_provider_uses_own_native_endpoint_and_parameters(provider, monkeypatch, tmp_path):
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return reply_for(provider)

    monkeypatch.setattr(requests, "post", post)
    settings = Settings(tmp_path, provider=provider, api_key=f"secret-{provider}")
    result = extract(settings)
    assert result["tasks"][0]["title"] == "提交报告"
    assert not result["tasks"][0]["needs_review"]
    assert len(calls) == 1
    url, request = calls[0]
    assert url == settings.base_url + ("/messages" if provider == "claude" else "/chat/completions")
    assert request["headers"]["Authorization"] == f"Bearer secret-{provider}"
    assert request["allow_redirects"] is False
    body = request["json"]
    assert body["model"] == settings.model
    assert "secret-" not in json.dumps(body)
    assert "secret-" not in repr(settings)
    if provider == "claude":
        assert request["headers"]["anthropic-version"] == "2026-10-21"
        assert body["system"]
        assert [message["role"] for message in body["messages"]] == ["user"]
        assert body["stream"] is False
    else:
        assert body["stream"] is True
        assert ("modalities" in body) == (provider == "qwen")
    if provider == "openai":
        assert "max_completion_tokens" in body and "max_tokens" not in body
    if provider == "deepseek":
        assert isinstance(body["messages"][1]["content"], str)


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_image_requests_are_mapped_to_provider_format(provider, monkeypatch, tmp_path):
    output = BytesIO()
    Image.new("RGB", (20, 20), "white").save(output, "PNG")
    attachment = prepare_attachment("screen.png", output.getvalue())
    captured = []
    monkeypatch.setattr(requests, "post", lambda url, **kwargs: (captured.append(kwargs) or reply_for(provider)))
    extract(Settings(tmp_path, provider=provider, api_key="test"), attachment)
    body = captured[0]["json"]
    parts = body["messages"][-1]["content"]
    if provider == "claude":
        image = next(part for part in parts if part["type"] == "image")
        assert image["source"]["type"] == "base64"
        assert image["source"]["media_type"] == "image/jpeg"
        assert not image["source"]["data"].startswith("data:")
    else:
        assert attachment in parts


def audio_attachment():
    output = BytesIO()
    with wave.open(output, "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(16000)
        recording.writeframes(b"\0\0" * 160)
    return prepare_attachment("recording.wav", output.getvalue())


def test_openai_audio_transcribes_then_extracts_using_same_provider(monkeypatch, tmp_path):
    calls = []
    transcript = "11月13日18:00提交报告"

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return HTTPResponse(body={"text": transcript}) if url.endswith("/audio/transcriptions") else chat_response()

    monkeypatch.setattr(requests, "post", post)
    settings = Settings(tmp_path, provider="openai", api_key="openai-test")
    result = extract(settings, audio_attachment())
    assert result["transcript"] == transcript
    assert len(calls) == 2
    assert calls[0][0] == settings.base_url + "/audio/transcriptions"
    assert calls[0][1]["data"] == {"model": "gpt-transcribe"}
    assert calls[0][1]["files"]["file"][1][:4] == b"RIFF"
    assert calls[1][0] == settings.base_url + "/chat/completions"
    parts = calls[1][1]["json"]["messages"][1]["content"]
    assert not any(part["type"] == "input_audio" for part in parts)
    assert any(transcript in part.get("text", "") for part in parts)
    assert all(call[1]["headers"]["Authorization"] == "Bearer openai-test" for call in calls)


@pytest.mark.parametrize("provider", ["claude", "deepseek"])
def test_unsupported_audio_never_sends_to_any_provider(provider, monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("Unsupported audio must be rejected before any network call")

    monkeypatch.setattr(requests, "post", forbidden)
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-be-used")
    with pytest.raises(ExtractionError, match="不支持录音"):
        extract(Settings(tmp_path, provider=provider, api_key="test"), audio_attachment())


@pytest.mark.parametrize("provider,model", [("deepseek", "deepseek-v4-pro"), ("deepseek", "deepseek-chat"), ("qwen", "qwen-plus"), ("openai", "gpt-3.5-turbo")])
def test_text_only_model_rejects_images_before_upload(provider, model, monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: pytest.fail("Unexpected upload"))
    with pytest.raises(ExtractionError, match="图片"):
        extract(Settings(tmp_path, provider=provider, model=model, api_key="test"), {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,TEST"}})


def test_failed_transcription_does_not_call_chat(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(requests, "post", lambda url, **kw: (calls.append(url) or HTTPResponse(status=503)))
    with pytest.raises(ExtractionError):
        extract(Settings(tmp_path, provider="openai", api_key="test"), audio_attachment())
    assert len(calls) == 1 and calls[0].endswith("/audio/transcriptions")


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_credentials_never_fall_back_to_another_provider(provider, monkeypatch, tmp_path):
    monkeypatch.setenv("STUDY_DATA_DIR", str(tmp_path))
    for key, defaults in PROVIDERS.items():
        monkeypatch.setenv(defaults.key_env, "qwen-only-secret" if key == "qwen" else "")
    settings = get_settings(provider)
    assert settings.ai_ready == (provider == "qwen")
    assert settings.api_key == ("qwen-only-secret" if provider == "qwen" else "")
    assert "qwen-only-secret" not in repr(settings)
    if provider != "qwen":
        monkeypatch.setattr(requests, "post", lambda *a, **kw: pytest.fail("Missing provider key should prevent upload"))
        with pytest.raises(ExtractionError, match=PROVIDERS[provider].key_env):
            extract(settings)


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_auth_failure_is_safe_for_every_provider(provider, monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: HTTPResponse(status=401, body={"error": "test-secret"}))
    with pytest.raises(ExtractionError) as error:
        extract(Settings(tmp_path, provider=provider, api_key="test-secret"))
    assert "test-secret" not in str(error.value)


@pytest.mark.parametrize("reason", [None, "length", "content_filter", "tool_calls"])
def test_chat_stream_requires_explicit_success(reason, monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: chat_response(reason))
    with pytest.raises(ExtractionError):
        extract(Settings(tmp_path, provider="openai", api_key="test"))


def test_claude_truncated_output_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: HTTPResponse(body={"stop_reason": "max_tokens", "content": [{"type": "text", "text": TASK_JSON}]}))
    with pytest.raises(ExtractionError, match="完整"):
        extract(Settings(tmp_path, provider="claude", api_key="test"))


def test_legacy_claude_version_uses_legacy_key_header(monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(requests, "post", lambda *a, **kw: (captured.append(kw) or reply_for("claude")))
    extract(Settings(tmp_path, provider="claude", api_key="test", anthropic_version="2023-06-01"))
    assert captured[0]["headers"]["x-api-key"] == "test"
    assert "Authorization" not in captured[0]["headers"]


def test_default_provider_and_aliases(monkeypatch, tmp_path):
    monkeypatch.setenv("STUDY_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "my-custom-gpt")
    assert get_settings().provider == "openai"
    assert get_settings().model == "my-custom-gpt"
    assert get_settings("anthropic").provider == "claude"
    with pytest.raises(ValueError, match="AI_PROVIDER"):
        get_settings("unknown")


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_model_list_uses_provider_auth_without_inference(provider, monkeypatch, tmp_path):
    calls = []

    def get(url, **kwargs):
        calls.append((url, kwargs))
        return HTTPResponse(body={"data": [{"id": "model-z"}, {"id": "model-a"}, {"id": "model-a"}]})

    monkeypatch.setattr(requests, "get", get)
    settings = Settings(tmp_path, provider=provider, api_key="test-key")
    assert fetch_models(settings) == ["model-a", "model-z"]
    assert calls[0][0] == settings.base_url + "/models"
    assert calls[0][1]["headers"]["Authorization"] == "Bearer test-key"
    assert calls[0][1]["allow_redirects"] is False


def test_profile_options_are_sent_to_inference(monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(requests, "post", lambda *a, **kwargs: (captured.append(kwargs) or chat_response()))
    extract(Settings(tmp_path, provider="openai", api_key="test", timeout_seconds=30,
                     max_output_tokens=2048, temperature=.2, reasoning_effort="low", json_mode=True))
    request = captured[0]
    assert request["timeout"] == (10, 30)
    assert request["json"]["max_completion_tokens"] == 2048
    assert request["json"]["temperature"] == .2
    assert request["json"]["reasoning_effort"] == "low"
    assert request["json"]["response_format"] == {"type": "json_object"}


def test_connection_probe_contains_no_user_study_data(monkeypatch, tmp_path):
    captured = []
    monkeypatch.setattr(requests, "post", lambda *a, **kwargs: (captured.append(kwargs) or chat_response()))
    assert check_connection(Settings(tmp_path, provider="openai", api_key="test", json_mode=True)) >= 0
    body = json.dumps(captured[0]["json"])
    assert "JSON" in body
    assert "资料来源" not in body
