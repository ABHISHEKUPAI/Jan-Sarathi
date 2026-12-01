from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

_DEFAULT_DATABASE_URL = "postgresql+psycopg://civicos:civicos_local_dev@localhost:5432/civicos"
_DEFAULT_SECRET_KEY = "dev-only-insecure-secret-key-change-in-production-32bytes"


class Settings(BaseSettings):
    app_name: str = "JanSaarthi"
    app_version: str = "0.2.0"

    database_url: str = _DEFAULT_DATABASE_URL
    test_database_url: str | None = None
    secret_key: str = Field(default=_DEFAULT_SECRET_KEY, min_length=32)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Automated SLA Breach & Escalation / Auto-Refiling Engine
    enable_escalation_scheduler: bool = True
    escalation_sweep_interval_seconds: int = 300
    escalation_initial_delay_seconds: int = 5
    escalation_unacknowledged_hours: float = 24.0
    escalation_tier2_cooldown_hours: float = 24.0

    # Cloud Speech-to-Text (Groq Whisper large-v3-turbo, optional fallback to local faster-whisper)
    groq_api_key: str | None = None
    groq_whisper_model: str = "whisper-large-v3-turbo"

    @field_validator("database_url", mode="before")
    @classmethod
    def _default_database_url_if_blank(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return _DEFAULT_DATABASE_URL
        return value

    @field_validator("secret_key", mode="before")
    @classmethod
    def _default_secret_key_if_blank(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return _DEFAULT_SECRET_KEY
        return value

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

