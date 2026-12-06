from dataclasses import dataclass, field
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)


@dataclass(frozen=True)
class ProviderDefaults:
    label: str
    key_env: str
    base_env: str
    model_env: str
    base_url: str
    model: str


PROVIDERS = {
    "qwen": ProviderDefaults("Qwen / 通义千问", "DASHSCOPE_API_KEY", "DASHSCOPE_BASE_URL", "QWEN_MODEL",
                             "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen3-omni-flash"),
    "openai": ProviderDefaults("OpenAI / GPT", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL",
                               "https://api.openai.com/v1", "gpt-6.1-sol"),
    "claude": ProviderDefaults("Anthropic / Claude", "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL",
                               "https://api.anthropic.com/v1", "claude-sonnet-5-5"),
    "deepseek": ProviderDefaults("DeepSeek", "DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL",
                                 "https://api.deepseek.com", "deepseek-flash"),
}


def normalize_provider(value: str) -> str:
    value = value.strip().lower()
    value = {"anthropic": "claude", "gpt": "openai", "gpts": "openai"}.get(value, value)
    if value not in PROVIDERS:
        raise ValueError("AI_PROVIDER 需为 qwen、openai、claude 或 deepseek。")
    return value


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    api_key: str = field(default="", repr=False)
    base_url: str = ""
    model: str = ""
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_mode: str = "ssl"
    smtp_username: str = ""
    smtp_password: str = field(default="", repr=False)
    smtp_from: str = ""
    smtp_to: str = ""
    provider: str = "qwen"
    transcription_model: str = "gpt-transcribe"
    anthropic_version: str = "2026-10-21"
    timeout_seconds: int = 60
    max_output_tokens: int = 6000
    temperature: float | None = None
    reasoning_effort: str | None = None
    json_mode: bool = False
    profile_id: int | None = None
    profile_name: str = ""
    configuration_issue: str = ""

    def __post_init__(self):
        provider = normalize_provider(self.provider)
        object.__setattr__(self, "provider", provider)
        defaults = PROVIDERS[provider]
        object.__setattr__(self, "base_url", (self.base_url.strip() or defaults.base_url).rstrip("/"))
        object.__setattr__(self, "model", self.model.strip() or defaults.model)

    @property
    def provider_label(self) -> str:
        return PROVIDERS[self.provider].label

    @property
    def key_env(self) -> str:
        return PROVIDERS[self.provider].key_env

    @property
    def supports_images(self) -> bool:
        model = self.model.lower()
        if self.provider == "deepseek":
            return model.startswith(("deepseek-flash", "deepseek-v4.1-flash", "deepseek-v4-flash-vision"))
        if self.provider == "qwen":
            return "omni" in model or "vl" in model
        if self.provider == "openai":
            return not model.startswith(("gpt-3.5", "o1-mini", "o3-mini"))
        return True

    @property
    def supports_audio(self) -> bool:
        return self.provider == "openai" or self.provider == "qwen" and "omni" in self.model.lower()

    @property
    def db_path(self) -> Path:
        return self.data_dir / "study.db"

    @property
    def ai_ready(self) -> bool:
        return bool(self.api_key.strip() and self.model.strip())

    @property
    def email_ready(self) -> bool:
        return bool(
            self.smtp_enabled and self.smtp_host and self.smtp_from and self.smtp_to
            and self.smtp_mode in {"ssl", "starttls"}
        )


def get_settings(provider: str | None = None) -> Settings:
    provider = normalize_provider(provider or os.getenv("AI_PROVIDER", "qwen"))
    defaults = PROVIDERS[provider]
    data_dir = Path(os.getenv("STUDY_DATA_DIR", "data"))
    if not data_dir.is_absolute():
        data_dir = ROOT / data_dir
    return Settings(
        data_dir=data_dir.resolve(),
        api_key=os.getenv(defaults.key_env, ""),
        base_url=os.getenv(defaults.base_env, defaults.base_url),
        model=os.getenv(defaults.model_env, defaults.model),
        smtp_enabled=os.getenv("SMTP_ENABLED", "false").lower() == "true",
        smtp_host=os.getenv("SMTP_HOST", ""),
        smtp_port=int(os.getenv("SMTP_PORT", "465")),
        smtp_mode=os.getenv("SMTP_MODE", "ssl").lower(),
        smtp_username=os.getenv("SMTP_USERNAME", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        smtp_from=os.getenv("SMTP_FROM", ""),
        smtp_to=os.getenv("SMTP_TO", ""),
        provider=provider,
        transcription_model=os.getenv("OPENAI_TRANSCRIPTION_MODEL", "gpt-transcribe"),
        anthropic_version=os.getenv("ANTHROPIC_VERSION", "2026-10-21"),
    )


def validate_ai_endpoint(base_url: str, route: str = "/chat/completions") -> str:
    parts = urlsplit(base_url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("模型地址必须是无账号密码的 HTTPS 地址，请检查 .env。")
    if parts.query or parts.fragment:
        raise ValueError("模型地址不能包含查询参数或片段。")
    if route not in {"/chat/completions", "/messages", "/audio/transcriptions", "/models"}:
        raise ValueError("模型接口路径无效。")
    return base_url.rstrip("/") + route
