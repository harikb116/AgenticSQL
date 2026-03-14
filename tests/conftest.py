"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _set_test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure tests never hit real services by default."""
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost:5432/test")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")


@pytest.fixture()
def schemas_dir() -> Path:
    """Return the path to the schemas directory."""
    return Path(__file__).resolve().parent.parent / "schemas"


@pytest.fixture()
def sample_schema_description() -> str:
    """A minimal schema description for testing LLM prompt construction."""
    return (
        "TABLE users\n"
        "  id INTEGER NOT NULL PK\n"
        "  email VARCHAR(255) NOT NULL  -- User email address\n"
        "  name VARCHAR(255) NOT NULL  -- Full display name\n"
        "\n"
        "TABLE orders\n"
        "  id INTEGER NOT NULL PK\n"
        "  user_id INTEGER NOT NULL  -- FK to users table\n"
        "  total NUMERIC(12,2) NOT NULL  -- Order total in USD\n"
        "  FK user_id -> users.id\n"
    )
