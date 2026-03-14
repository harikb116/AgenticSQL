"""Tests for the executor module."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from agentic_sql.executor import (
    ExecutionResult,
    OutputFormat,
    ReadOnlyViolationError,
    execute_query,
)


class TestExecuteQuery:
    def test_blocks_non_select(self) -> None:
        with pytest.raises(ReadOnlyViolationError, match="forbidden keywords"):
            execute_query(
                sql="DELETE FROM users",
                database_url="postgresql://localhost/test",
                read_only=True,
            )

    def test_allows_mutation_when_read_only_disabled(self) -> None:
        """When read_only=False, mutations pass the guard (execution may still fail)."""
        with patch("agentic_sql.executor.execute_raw", return_value=[]):
            result = execute_query(
                sql="DELETE FROM users WHERE id = 999",
                database_url="postgresql://localhost/test",
                read_only=False,
            )
            assert result.row_count == 0

    def test_formats_as_json(self) -> None:
        rows = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]
        with patch("agentic_sql.executor.execute_raw", return_value=rows):
            result = execute_query(
                sql="SELECT * FROM users",
                database_url="postgresql://localhost/test",
                fmt=OutputFormat.JSON,
            )
            assert result.format == OutputFormat.JSON
            assert '"Alice"' in result.formatted
            assert result.row_count == 2

    def test_truncates_rows(self) -> None:
        rows = [{"id": i} for i in range(100)]
        with patch("agentic_sql.executor.execute_raw", return_value=rows):
            result = execute_query(
                sql="SELECT * FROM big_table",
                database_url="postgresql://localhost/test",
                max_rows=10,
            )
            assert result.row_count == 10
            assert result.truncated is True

    def test_csv_format(self) -> None:
        rows = [{"id": 1, "name": "Alice"}]
        with patch("agentic_sql.executor.execute_raw", return_value=rows):
            result = execute_query(
                sql="SELECT * FROM users",
                database_url="postgresql://localhost/test",
                fmt=OutputFormat.CSV,
            )
            assert "id,name" in result.formatted
            assert "1,Alice" in result.formatted


class TestExecutionResult:
    def test_to_dict(self) -> None:
        result = ExecutionResult(
            sql="SELECT 1",
            rows=[{"col": 1}],
            row_count=1,
            truncated=False,
            formatted="| col |\n| 1 |",
            format=OutputFormat.TABLE,
        )
        d = result.to_dict()
        assert d["sql"] == "SELECT 1"
        assert d["row_count"] == 1
        assert d["format"] == "table"
