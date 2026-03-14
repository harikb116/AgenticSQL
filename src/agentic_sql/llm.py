"""LLM integration — converts natural language to SQL via OpenRouter."""

from __future__ import annotations

import logging
import re

import httpx

from agentic_sql.config import get_settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a SQL expert. Given the database schema below, convert the user's \
natural language question into a single, valid PostgreSQL SELECT query.

Rules:
- Output ONLY the SQL query — no explanations, no markdown fences.
- Use only tables and columns that exist in the schema.
- Always qualify column names with table aliases when joining.
- Do not use DELETE, UPDATE, INSERT, DROP, ALTER, TRUNCATE, or any DDL/DML.
- If the question cannot be answered with the given schema, reply with exactly: \
UNABLE_TO_GENERATE

Schema:
{schema}
"""


class LLMError(Exception):
    """Raised when the LLM call fails or returns an unusable response."""


async def generate_sql(
    question: str,
    schema_description: str,
    *,
    model: str | None = None,
) -> str:
    """Send *question* + schema context to OpenRouter and return the SQL string.

    Parameters
    ----------
    question:
        The user's natural-language question.
    schema_description:
        A text representation of the database schema (tables, columns, types).
    model:
        Override the model from settings (e.g. ``"anthropic/claude-3.5-sonnet"``).

    Returns
    -------
    str
        A raw SQL ``SELECT`` statement.

    Raises
    ------
    LLMError
        If the API call fails or the model cannot produce a valid query.
    """
    settings = get_settings()
    model = model or settings.openrouter_model

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(schema=schema_description)},
        {"role": "user", "content": question},
    ]

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": 1024,
    }

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/agenticsql",
        "X-Title": "AgenticSQL",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(
                f"{settings.openrouter_base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error(
                "OpenRouter API error: %s %s", exc.response.status_code, exc.response.text
            )
            raise LLMError(f"OpenRouter returned {exc.response.status_code}") from exc
        except httpx.RequestError as exc:
            logger.error("OpenRouter request failed: %s", exc)
            raise LLMError(f"Request to OpenRouter failed: {exc}") from exc

    data = resp.json()
    content: str = data["choices"][0]["message"]["content"].strip()

    if content == "UNABLE_TO_GENERATE":
        raise LLMError("The model could not generate a query for this question.")

    sql = _clean_sql(content)
    return sql


def _clean_sql(raw: str) -> str:
    """Strip markdown fences and trailing semicolons from LLM output."""
    # Remove ```sql ... ``` fences if present
    match = re.search(r"```(?:sql)?\s*(.*?)```", raw, re.DOTALL)
    if match:
        raw = match.group(1)
    return raw.strip().rstrip(";")


def validate_read_only(sql: str) -> bool:
    """Return ``True`` if the SQL is a safe read-only query."""
    forbidden = re.compile(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b",
        re.IGNORECASE,
    )
    return not bool(forbidden.search(sql))
