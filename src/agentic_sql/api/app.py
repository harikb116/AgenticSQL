"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentic_sql.api.routes import router
from agentic_sql.database import dispose_all

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup / shutdown hooks."""
    logger.info("AgenticSQL API starting up")
    yield
    logger.info("AgenticSQL API shutting down")
    dispose_all()


app = FastAPI(
    title="AgenticSQL",
    description="Natural language to SQL chatbot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)
