"""Interactive CLI chatbot powered by Typer + Rich."""

from __future__ import annotations

import asyncio
import logging

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from schemas.registry import SchemaRegistry

from agentic_sql.config import get_settings
from agentic_sql.executor import (
    ExecutionError,
    OutputFormat,
    ReadOnlyViolationError,
    execute_query,
)
from agentic_sql.llm import LLMError, generate_sql

app = typer.Typer(
    name="agentic-sql",
    help="Natural language to SQL chatbot",
    no_args_is_help=True,
)
console = Console()
logger = logging.getLogger(__name__)


@app.command()
def chat(
    schema: str = typer.Option(
        "",
        "--schema",
        "-s",
        help="Target schema name (leave empty for default DB)",
    ),
    format: OutputFormat = typer.Option(
        OutputFormat.TABLE,
        "--format",
        "-f",
        help="Output format: table, json, csv",
    ),
    model: str = typer.Option(
        "",
        "--model",
        "-m",
        help="Override the LLM model",
    ),
) -> None:
    """Start an interactive chat session."""
    settings = get_settings()
    registry = SchemaRegistry()
    registry.discover()

    # Resolve schema
    if schema:
        try:
            cfg = registry.get(schema)
        except KeyError:
            console.print(
                f"[red]Schema '{schema}' not found.[/red] Available: {registry.list_schemas()}"
            )
            raise typer.Exit(1) from None
        cfg.resolve_url()
        database_url = cfg.database_url
        schema_desc = registry.get_schema_description(schema)
        read_only = cfg.read_only
        console.print(f"[dim]Connected to schema:[/dim] [bold]{schema}[/bold]")
    else:
        database_url = settings.database_url
        schema_desc = "(No schema selected — using default database)"
        read_only = settings.sql_read_only
        console.print("[dim]Using default database[/dim]")

    console.print(
        Panel(
            "Type your question in natural language.\n"
            "Commands: [bold]/sql[/bold] (show last SQL), "
            "[bold]/quit[/bold] (exit)",
            title="AgenticSQL Chat",
            border_style="blue",
        )
    )

    last_sql = ""

    while True:
        try:
            question = console.input("[bold green]> [/bold green]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break

        if not question:
            continue
        if question.lower() in ("/quit", "/exit", "/q"):
            console.print("[dim]Goodbye![/dim]")
            break
        if question.lower() == "/sql":
            if last_sql:
                console.print(Syntax(last_sql, "sql", theme="monokai"))
            else:
                console.print("[dim]No query generated yet.[/dim]")
            continue

        # Generate SQL
        with console.status("[bold blue]Thinking...[/bold blue]"):
            try:
                sql = asyncio.run(
                    generate_sql(
                        question=question,
                        schema_description=schema_desc,
                        model=model or None,
                    )
                )
            except LLMError as exc:
                console.print(f"[red]LLM error:[/red] {exc}")
                continue

        last_sql = sql
        console.print(Syntax(sql, "sql", theme="monokai", line_numbers=False))

        # Execute
        try:
            result = execute_query(
                sql=sql,
                database_url=database_url,
                fmt=format,
                read_only=read_only,
            )
        except ReadOnlyViolationError as exc:
            console.print(f"[red]Blocked:[/red] {exc}")
            continue
        except ExecutionError as exc:
            console.print(f"[red]Execution error:[/red] {exc}")
            continue

        console.print(result.formatted)
        if result.truncated:
            console.print(f"[yellow]Results truncated to {result.row_count} rows[/yellow]")


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", "-h"),
    port: int = typer.Option(8000, "--port", "-p"),
    reload: bool = typer.Option(False, "--reload", "-r"),
) -> None:
    """Start the FastAPI server."""
    import uvicorn

    uvicorn.run(
        "agentic_sql.api.app:app",
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def schemas() -> None:
    """List all registered schemas."""
    registry = SchemaRegistry()
    names = registry.discover()
    if not names:
        console.print("[yellow]No schemas found.[/yellow]")
        return
    for name in names:
        cfg = registry.get(name)
        console.print(f"  [bold]{name}[/bold] — {cfg.description}")


if __name__ == "__main__":
    app()
