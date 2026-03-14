"""Centralised configuration — loaded once from environment / .env file."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class AppEnv(StrEnum):
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"


class Settings(BaseSettings):
    """All application settings.  Values are read from environment variables
    (case-insensitive) and an optional ``.env`` file at the project root."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM (OpenRouter) ─────────────────────────────────────────
    openrouter_api_key: str = Field(description="OpenRouter API key")
    openrouter_model: str = Field(default="openai/gpt-4o", description="Model to use")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        description="OpenRouter base URL",
    )

    # ── Database ─────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql://localhost:5432/mydb",
        description="Default database URL (fallback when no schema is selected)",
    )

    # ── Application ──────────────────────────────────────────────
    app_env: AppEnv = Field(default=AppEnv.DEVELOPMENT)
    log_level: str = Field(default="INFO")
    max_rows: int = Field(default=500, description="Max rows returned per query")
    sql_read_only: bool = Field(default=True, description="Only allow SELECT queries")

    # ── API Server ───────────────────────────────────────────────
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    # ── Schema registry ──────────────────────────────────────────
    schemas_dir: Path = Field(
        default=PROJECT_ROOT / "schemas",
        description="Directory containing schema definitions",
    )

    @field_validator("log_level")
    @classmethod
    def _normalise_log_level(cls, v: str) -> str:
        return v.upper()


def get_settings() -> Settings:
    """Return a cached ``Settings`` instance."""
    return Settings()  # type: ignore[call-arg]
