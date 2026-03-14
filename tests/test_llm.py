"""Tests for the LLM module."""

from __future__ import annotations

import pytest

from agentic_sql.llm import _clean_sql, validate_read_only


class TestCleanSql:
    def test_strips_markdown_fences(self) -> None:
        raw = "```sql\nSELECT * FROM users\n```"
        assert _clean_sql(raw) == "SELECT * FROM users"

    def test_strips_plain_fences(self) -> None:
        raw = "```\nSELECT 1\n```"
        assert _clean_sql(raw) == "SELECT 1"

    def test_strips_trailing_semicolon(self) -> None:
        raw = "SELECT * FROM users;"
        assert _clean_sql(raw) == "SELECT * FROM users"

    def test_preserves_clean_sql(self) -> None:
        raw = "SELECT id, name FROM products WHERE price > 10"
        assert _clean_sql(raw) == raw

    def test_strips_whitespace(self) -> None:
        raw = "  \n  SELECT 1  \n  "
        assert _clean_sql(raw) == "SELECT 1"


class TestValidateReadOnly:
    @pytest.mark.parametrize(
        "sql",
        [
            "SELECT * FROM users",
            "SELECT u.name, COUNT(o.id) FROM users u JOIN orders o ON u.id = o.user_id GROUP BY u.name",
            "WITH cte AS (SELECT 1) SELECT * FROM cte",
        ],
    )
    def test_allows_select(self, sql: str) -> None:
        assert validate_read_only(sql) is True

    @pytest.mark.parametrize(
        "sql",
        [
            "DELETE FROM users WHERE id = 1",
            "INSERT INTO users (name) VALUES ('test')",
            "UPDATE users SET name = 'test'",
            "DROP TABLE users",
            "ALTER TABLE users ADD COLUMN age INT",
            "TRUNCATE users",
        ],
    )
    def test_blocks_mutations(self, sql: str) -> None:
        assert validate_read_only(sql) is False
