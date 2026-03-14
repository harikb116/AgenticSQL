# AgenticSQL

Natural language to SQL chatbot with multi-schema support.

## Quick Start

```bash
cp .env.example .env        # fill in your secrets
uv sync --all-extras        # install dependencies
uv run agentic-sql chat     # interactive CLI
uv run uvicorn agentic_sql.api.app:app --reload  # API server
```
