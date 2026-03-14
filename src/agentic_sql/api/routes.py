"""API routes for AgenticSQL."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from schemas.registry import SchemaRegistry

from agentic_sql.config import get_settings
from agentic_sql.executor import (
    ExecutionError,
    OutputFormat,
    ReadOnlyViolationError,
    execute_query,
)
from agentic_sql.llm import LLMError, generate_sql

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Request / Response models ─────────────────────────────────────


class QueryRequest(BaseModel):
    question: str = Field(description="Natural language question")
    schema_name: str = Field(
        default="",
        description="Target schema name (empty = use default DATABASE_URL)",
    )
    format: OutputFormat = Field(default=OutputFormat.TABLE)
    model: str | None = Field(
        default=None,
        description="Override the LLM model (e.g. 'anthropic/claude-3.5-sonnet')",
    )


class QueryResponse(BaseModel):
    sql: str
    rows: list[dict[str, object]]
    row_count: int
    truncated: bool
    formatted: str
    format: str


class SchemaListResponse(BaseModel):
    schemas: list[str]


# ── Endpoints ─────────────────────────────────────────────────────


@router.post("/query", response_model=QueryResponse)
async def query(req: QueryRequest) -> QueryResponse:
    """Convert a natural language question to SQL, execute it, and return results."""
    settings = get_settings()
    registry = SchemaRegistry()
    registry.discover()

    # Resolve database URL and schema description
    if req.schema_name:
        try:
            cfg = registry.get(req.schema_name)
        except KeyError as exc:
            raise HTTPException(
                status_code=404,
                detail=f"Schema '{req.schema_name}' not found. "
                f"Available: {registry.list_schemas()}",
            ) from exc
        cfg.resolve_url()
        database_url = cfg.database_url
        schema_desc = registry.get_schema_description(req.schema_name)
        read_only = cfg.read_only
    else:
        database_url = settings.database_url
        schema_desc = "(No schema selected — using default database)"
        read_only = settings.sql_read_only

    # Generate SQL via LLM
    try:
        sql = await generate_sql(
            question=req.question,
            schema_description=schema_desc,
            model=req.model,
        )
    except LLMError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Execute
    try:
        result = execute_query(
            sql=sql,
            database_url=database_url,
            fmt=req.format,
            read_only=read_only,
        )
    except ReadOnlyViolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ExecutionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return QueryResponse(**result.to_dict())


@router.get("/schemas", response_model=SchemaListResponse)
async def list_schemas() -> SchemaListResponse:
    """List all registered schemas."""
    registry = SchemaRegistry()
    names = registry.discover()
    return SchemaListResponse(schemas=names)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
