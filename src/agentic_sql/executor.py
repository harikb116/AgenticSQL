"""SQL execution and result formatting.

Takes a generated SQL string, runs it against the target database, and
returns results in the requested format (table, JSON, CSV).
"""

from __future__ import annotations

import csv
import io
import json
import logging
from enum import StrEnum
from typing import Any

from tabulate import tabulate

from agentic_sql.config import get_settings
from agentic_sql.database import execute_raw
from agentic_sql.llm import validate_read_only

logger = logging.getLogger(__name__)


class OutputFormat(StrEnum):
    TABLE = "table"
    JSON = "json"
    CSV = "csv"


class ExecutionError(Exception):
    """Raised when SQL execution fails."""


class ReadOnlyViolationError(ExecutionError):
    """Raised when a non-SELECT statement is blocked."""


def execute_query(
    sql: str,
    database_url: str,
    *,
    fmt: OutputFormat = OutputFormat.TABLE,
    max_rows: int | None = None,
    read_only: bool = True,
) -> ExecutionResult:
    """Execute *sql* and return formatted results.

    Parameters
    ----------
    sql:
        The SQL query to execute.
    database_url:
        Target database connection string.
    fmt:
        Desired output format.
    max_rows:
        Override the global ``MAX_ROWS`` setting.
    read_only:
        When ``True``, reject any non-SELECT statement.
    """
    if read_only and not validate_read_only(sql):
        raise ReadOnlyViolationError(
            "Only SELECT queries are allowed. The query contains forbidden keywords."
        )

    settings = get_settings()
    max_rows = max_rows or settings.max_rows

    try:
        rows = execute_raw(database_url, sql)
    except Exception as exc:
        logger.error("SQL execution failed: %s", exc)
        raise ExecutionError(f"Query failed: {exc}") from exc

    truncated = len(rows) > max_rows
    rows = rows[:max_rows]

    formatted = _format_rows(rows, fmt)
    return ExecutionResult(
        sql=sql,
        rows=rows,
        row_count=len(rows),
        truncated=truncated,
        formatted=formatted,
        format=fmt,
    )


class ExecutionResult:
    """Container for query results."""

    __slots__ = ("format", "formatted", "row_count", "rows", "sql", "truncated")

    def __init__(
        self,
        sql: str,
        rows: list[dict[str, Any]],
        row_count: int,
        truncated: bool,
        formatted: str,
        format: OutputFormat,
    ) -> None:
        self.sql = sql
        self.rows = rows
        self.row_count = row_count
        self.truncated = truncated
        self.formatted = formatted
        self.format = format

    def to_dict(self) -> dict[str, Any]:
        """Serialise for API responses."""
        return {
            "sql": self.sql,
            "rows": self.rows,
            "row_count": self.row_count,
            "truncated": self.truncated,
            "formatted": self.formatted,
            "format": self.format.value,
        }


# ── Formatters ────────────────────────────────────────────────────


def _format_rows(rows: list[dict[str, Any]], fmt: OutputFormat) -> str:
    if not rows:
        return "(no results)"

    if fmt == OutputFormat.TABLE:
        return tabulate(rows, headers="keys", tablefmt="psql")

    if fmt == OutputFormat.JSON:
        return json.dumps(rows, indent=2, default=str)

    if fmt == OutputFormat.CSV:
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue()

    return str(rows)  # fallback
