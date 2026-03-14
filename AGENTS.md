# AGENTS.md — Coding Guidelines for AgenticSQL

## Project Overview

AgenticSQL is a natural language to SQL chatbot with multi-schema support.
It converts user questions into PostgreSQL queries via OpenRouter LLMs, executes
them, and returns formatted results. It exposes both a CLI (Typer) and a REST API
(FastAPI).

**Stack:** Python 3.12+ · uv · SQLAlchemy 2 · FastAPI · Typer · OpenRouter · PostgreSQL

## Repository Layout

```
src/agentic_sql/          # Main package (installed as editable via hatch)
  config.py               # Pydantic Settings — all env vars loaded from .env
  database.py             # Engine factory, session management, raw SQL execution
  llm.py                  # OpenRouter integration — NL → SQL conversion
  executor.py             # SQL execution + result formatting (table/JSON/CSV)
  cli.py                  # Typer CLI — interactive chat, serve, schemas commands
  api/
    app.py                # FastAPI app factory with lifespan
    routes.py             # /query, /schemas, /health endpoints
schemas/                  # Schema registry (each DB gets its own subfolder)
  registry.py             # Auto-discovers schemas, loads models or introspects DB
  example_ecommerce/      # Sample schema
    config.yaml           # DB metadata + env var reference for connection string
    models.py             # SQLAlchemy declarative models (rich LLM context)
tests/                    # pytest test suite
  conftest.py             # Shared fixtures (auto-sets test env vars)
  test_llm.py             # LLM utility tests (SQL cleaning, validation)
  test_executor.py        # Executor tests (formatting, read-only guard)
  test_api.py             # FastAPI endpoint tests
  test_registry.py        # Schema registry tests
```

## Build / Run Commands

```bash
# Install all dependencies (including dev)
uv sync --all-extras

# Run the full test suite
uv run pytest

# Run a single test file
uv run pytest tests/test_llm.py

# Run a single test by name
uv run pytest tests/test_llm.py::TestCleanSql::test_strips_markdown_fences

# Run tests matching a keyword
uv run pytest -k "read_only"

# Run tests with coverage
uv run pytest --cov=agentic_sql --cov-report=term-missing

# Lint (check only)
uv run ruff check .

# Lint with auto-fix
uv run ruff check . --fix

# Format (check only)
uv run ruff format --check .

# Format (apply)
uv run ruff format .

# Type check
uv run mypy src/

# Start the API server
uv run uvicorn agentic_sql.api.app:app --reload

# Interactive CLI chat
uv run agentic-sql chat --schema example_ecommerce

# List registered schemas
uv run agentic-sql schemas
```

## Code Style Guidelines

### Formatting & Linting

- **Formatter/linter:** Ruff (configured in `pyproject.toml`)
- **Line length:** 99 characters
- **Quote style:** Double quotes (`"`)
- **Indent style:** 4 spaces
- Always run `uv run ruff check . --fix && uv run ruff format .` before committing

### Imports

- Use `from __future__ import annotations` in all `src/` and `tests/` files
- **Exception:** Do NOT use it in `schemas/*/models.py` — it breaks SQLAlchemy's
  runtime annotation introspection for `Mapped[]` types
- Import order (enforced by ruff isort):
  1. Standard library
  2. Third-party packages
  3. `schemas` package (configured as known-third-party)
  4. `agentic_sql` package (first-party)
- Use absolute imports everywhere; no relative imports

### Types & Annotations

- All functions must have full type annotations (params + return)
- Use `str | None` union syntax (not `Optional[str]`)
- Use `list[...]`, `dict[...]` lowercase generics (not `List`, `Dict`)
- Use `StrEnum` (not `str, Enum`) for string enumerations
- Pydantic models use `Field()` with descriptions for API-facing fields
- SQLAlchemy models use `Mapped[T]` + `mapped_column()` declarative style

### Naming Conventions

- **Files/modules:** `snake_case.py`
- **Classes:** `PascalCase` (e.g., `SchemaRegistry`, `QueryRequest`)
- **Functions/methods:** `snake_case` (e.g., `get_settings`, `execute_query`)
- **Constants:** `UPPER_SNAKE_CASE` (e.g., `SYSTEM_PROMPT`, `PROJECT_ROOT`)
- **Private:** Prefix with `_` (e.g., `_engines`, `_clean_sql`, `_format_rows`)
- **Exceptions:** Must end with `Error` suffix (e.g., `LLMError`, `ExecutionError`,
  `ReadOnlyViolationError`)

### Error Handling

- Define domain-specific exceptions in the module that raises them
- Always chain exceptions: `raise XError("msg") from exc` (or `from None`)
- In FastAPI routes, catch domain exceptions and convert to `HTTPException`
- In CLI, catch exceptions and print user-friendly Rich-formatted messages
- Never catch bare `Exception` except in top-level handlers

### Docstrings

- Use triple-double-quote docstrings on all public functions, classes, and modules
- Use NumPy-style docstring format for parameters:
  ```python
  def func(x: int) -> str:
      """Short summary.

      Parameters
      ----------
      x:
          Description of x.

      Returns
      -------
      str
          Description of return value.
      """
  ```

### Testing

- Test files: `tests/test_<module>.py`
- Group related tests in classes: `class TestFeatureName:`
- Use `pytest.fixture` for shared setup (see `conftest.py`)
- Use `unittest.mock.patch` to mock external calls (DB, HTTP)
- Use `pytest.mark.parametrize` for table-driven tests
- The `conftest.py` auto-sets test env vars — tests never hit real services
- FastAPI tests use `fastapi.testclient.TestClient`

## Configuration

- All environment variables are defined in `src/agentic_sql/config.py` using
  `pydantic-settings` `BaseSettings`
- Secrets go in `.env` (never committed); copy `.env.example` as template
- Per-schema DB URLs are referenced by env var name in `schemas/*/config.yaml`
- Access settings via `get_settings()` — never read `os.environ` directly

## Adding a New Schema

1. Create `schemas/<name>/` directory with `__init__.py`
2. Add `config.yaml` with: `name`, `description`, `database_url_env`, `read_only`
3. Optionally add `models.py` with SQLAlchemy declarative models (extends a local `Base`)
4. Add the env var (e.g., `MYDB_DATABASE_URL`) to `.env`
5. The registry auto-discovers it — no code changes needed

## Key Architecture Decisions

- **Read-only by default:** SQL queries are validated to block mutations unless
  explicitly disabled per-schema
- **Schema registry pattern:** Each DB is a self-contained folder with its own
  config + optional models; auto-discovered at startup
- **Models optional:** Schemas with `models.py` get rich LLM context; those without
  are introspected from the live database at runtime
- **Engine caching:** `database.py` caches engines by URL to avoid duplicate pools
