"""Database engine factory and session management.

Provides per-schema engine caching so each schema gets its own connection pool.
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)

# Cache engines by database URL to avoid creating duplicate pools.
_engines: dict[str, Engine] = {}


def get_engine(database_url: str) -> Engine:
    """Return a (cached) SQLAlchemy engine for the given URL."""
    if database_url not in _engines:
        logger.info("Creating engine for %s", database_url.split("@")[-1])
        _engines[database_url] = create_engine(
            database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
    return _engines[database_url]


def get_session_factory(database_url: str) -> sessionmaker[Session]:
    """Return a ``sessionmaker`` bound to the engine for *database_url*."""
    engine = get_engine(database_url)
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def get_session(database_url: str) -> Generator[Session, None, None]:
    """Context manager that yields a session and handles commit/rollback."""
    factory = get_session_factory(database_url)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def execute_raw(database_url: str, sql: str) -> list[dict[str, object]]:
    """Execute a raw SQL string and return rows as a list of dicts.

    This is used by the executor to run LLM-generated queries.
    """
    engine = get_engine(database_url)
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        columns = list(result.keys())
        return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]


def dispose_all() -> None:
    """Dispose all cached engines — call on shutdown."""
    for engine in _engines.values():
        engine.dispose()
    _engines.clear()
