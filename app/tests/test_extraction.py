import base64
from datetime import datetime
from io import BytesIO
import json

from PIL import Image
import pytest
import requests

from study_assistant.config import Settings, validate_ai_endpoint
from study_assistant.extraction import (
    ExtractionError, build_messages, extract_with_ai,
    parse_result, prepare_attachment, source_fingerprint,
)
from study_assistant.timeutils import LOCAL_TZ

REFERENCE = datetime(2026, 11, 7, 10, tzinfo=LOCAL_TZ)


def test_normalizer_flags_date_only_and_missing_evidence():
    result = parse_result(json.dumps({"tasks": [{"title": "提交作业", "due_at": "2026-11-13", "source_quote": "捏造的原文"}]}), evidence_text="请提交作业")
    assert result["tasks"][0]["due_at"] == ""
    assert result["tasks"][0]["needs_review"]
    assert result["warnings"]


@pytest.mark.parametrize("raw", ['{"tasks":', '[]', '{"tasks":"bad"}', '{"tasks":[{"title":"x","needs_review":"false"}]}'])
def test_rejects_malformed_model_response(raw):
    with pytest.raises(ExtractionError):
        parse_result(raw)


def test_images_are_validated_and_reencoded():
    output = BytesIO()
    Image.new("RGB", (40, 30), "white").save(output, "PNG")
    attachment = prepare_attachment("screen.png", output.getvalue())
    encoded = attachment["image_url"]["url"].split(",", 1)[1]
    with Image.open(BytesIO(base64.b64decode(encoded))) as image:
        assert image.format == "JPEG"
        assert not image.getexif()
    with pytest.raises(ExtractionError):
        prepare_attachment("screen.png", b"not an image")
    with pytest.raises(ExtractionError):
        prepare_attachment("voice.wav", b"not audio")
    with pytest.raises(ExtractionError):
        prepare_attachment("voice.mp3", b"x" * (6 * 1024 * 1024 + 1))


class FakeResponse:
    status_code = 200

    def __init__(self, lines):
        self.lines = lines

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_lines(self, **kwargs):
        yield from self.lines


def test_multimodal_sse_request_and_credential_handling(monkeypatch, tmp_path):
    calls = []
    raw = json.dumps({"tasks": [{"title": "提交提纲", "source_quote": "请提交提纲", "due_at": "2026-11-13 18:00"}]}, ensure_ascii=False)
    lines = ["data: " + json.dumps({"choices": [{"delta": {"content": raw}, "finish_reason": "stop"}]}), "data: [DONE]"]

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse(lines)

    monkeypatch.setattr(requests, "post", post)
    settings = Settings(tmp_path, api_key="test-secret")
    attachment = {"type": "input_audio", "input_audio": {"data": "data:audio/wav;base64,TEST", "format": "wav"}}
    result = extract_with_ai(settings, text="", attachment=attachment, source_type="个人备忘", reference_at=REFERENCE)
    assert result["tasks"][0]["title"] == "提交提纲"
    _, request = calls[0]
    assert request["json"]["stream"] is True
    assert request["json"]["modalities"] == ["text"]
    assert request["json"]["messages"][1]["content"][1] == attachment
    assert "test-secret" not in repr(settings)
    assert "test-secret" not in json.dumps(request["json"])
    assert request["allow_redirects"] is False


def test_stream_cutoff_is_not_accepted(monkeypatch, tmp_path):
    raw = '{"tasks":[{"title":"看似完整"}]}'
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: FakeResponse([
        "data: " + json.dumps({"choices": [{"delta": {"content": raw}}]})]))
    with pytest.raises(ExtractionError, match="不完整"):
        extract_with_ai(Settings(tmp_path, api_key="test"), text="通知", attachment=None, source_type="个人备忘", reference_at=REFERENCE)


@pytest.mark.parametrize("url", ["http://localhost/x", "https://user:password@example.com/x", "https://example.com/x?key=secret"])
def test_invalid_endpoints_rejected(url):
    with pytest.raises(ValueError):
        validate_ai_endpoint(url)


def test_repeat_explicit_date_fingerprint_does_not_depend_on_clock():
    text = "11月13日23:59提交作业"
    assert source_fingerprint("个人备忘", text, None, REFERENCE) == source_fingerprint("个人备忘", text, None, REFERENCE.replace(hour=11))
    assert source_fingerprint("个人备忘", "明天提交作业", None, REFERENCE) != source_fingerprint("个人备忘", "明天提交作业", None, REFERENCE.replace(day=8))
