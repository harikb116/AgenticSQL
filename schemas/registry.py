"""Schema registry — discovers, loads, and manages database schema definitions.

Each schema lives in its own subdirectory under ``schemas/`` and contains:
- ``config.yaml`` — metadata (name, DB env var, flags)
- ``models.py``   — (optional) SQLAlchemy models for rich LLM context

If ``models.py`` is absent the registry can still introspect the live database
at runtime via :func:`introspect_schema`.
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

import yaml
from sqlalchemy import MetaData, create_engine, inspect

from agentic_sql.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SchemaConfig:
    """Parsed representation of a schema's ``config.yaml``."""

    name: str
    description: str
    database_url_env: str
    read_only: bool = True
    use_models: bool = True
    path: Path = field(default_factory=lambda: Path("."))

    # Resolved at load time
    database_url: str = field(default="", repr=False)

    def resolve_url(self) -> str:
        """Read the actual connection string from the environment."""
        url = os.environ.get(self.database_url_env, "")
        if not url:
            logger.warning(
                "Env var %s not set for schema '%s'; falling back to DATABASE_URL",
                self.database_url_env,
                self.name,
            )
            url = get_settings().database_url
        self.database_url = url
        return url


class SchemaRegistry:
    """Discovers and manages all registered schemas."""

    def __init__(self, schemas_dir: Path | None = None) -> None:
        self._schemas_dir = schemas_dir or get_settings().schemas_dir
        self._schemas: dict[str, SchemaConfig] = {}
        self._models_cache: dict[str, ModuleType] = {}

    # ── Discovery ─────────────────────────────────────────────────

    def discover(self) -> list[str]:
        """Scan ``schemas_dir`` for schema folders and load their configs.

        Returns a list of discovered schema names.
        """
        self._schemas.clear()
        if not self._schemas_dir.is_dir():
            logger.warning("Schemas directory not found: %s", self._schemas_dir)
            return []

        for child in sorted(self._schemas_dir.iterdir()):
            config_path = child / "config.yaml"
            if child.is_dir() and config_path.exists():
                try:
                    cfg = self._load_config(config_path, child)
                    self._schemas[cfg.name] = cfg
                    logger.info("Registered schema: %s", cfg.name)
                except Exception:
                    logger.exception("Failed to load schema from %s", child)

        return list(self._schemas.keys())

    # ── Accessors ─────────────────────────────────────────────────

    def list_schemas(self) -> list[str]:
        """Return names of all registered schemas."""
        return list(self._schemas.keys())

    def get(self, name: str) -> SchemaConfig:
        """Get a schema config by name. Raises ``KeyError`` if not found."""
        return self._schemas[name]

    def get_models_module(self, name: str) -> ModuleType | None:
        """Dynamically import the ``models.py`` for the given schema.

        Returns ``None`` when the schema has no models file.
        """
        if name in self._models_cache:
            return self._models_cache[name]

        cfg = self.get(name)
        models_path = cfg.path / "models.py"
        if not models_path.exists():
            return None

        module_name = f"schemas.{name}.models"
        spec = importlib.util.spec_from_file_location(module_name, models_path)
        if spec is None or spec.loader is None:
            return None

        mod = importlib.util.module_from_spec(spec)
        # Register in sys.modules BEFORE exec so SQLAlchemy can resolve annotations
        import sys

        sys.modules[module_name] = mod
        spec.loader.exec_module(mod)
        self._models_cache[name] = mod
        return mod

    def get_schema_description(self, name: str) -> str:
        """Build a human-/LLM-readable description of the schema.

        Prefers model metadata when available; falls back to live introspection.
        """
        cfg = self.get(name)
        mod = self.get_models_module(name) if cfg.use_models else None

        if mod is not None:
            return self._describe_from_models(mod)

        # Fallback: introspect from live DB
        cfg.resolve_url()
        return self._describe_from_introspection(cfg.database_url)

    # ── Internals ─────────────────────────────────────────────────

    @staticmethod
    def _load_config(path: Path, folder: Path) -> SchemaConfig:
        with open(path) as f:
            raw = yaml.safe_load(f)
        cfg = SchemaConfig(
            name=raw["name"],
            description=raw.get("description", ""),
            database_url_env=raw["database_url_env"],
            read_only=raw.get("read_only", True),
            use_models=raw.get("use_models", True),
            path=folder,
        )
        return cfg

    @staticmethod
    def _describe_from_models(mod: ModuleType) -> str:
        """Extract table/column info from SQLAlchemy declarative models."""
        lines: list[str] = []
        base_cls = getattr(mod, "Base", None)
        if base_cls is None:
            return "(no Base class found in models module)"

        metadata: MetaData = base_cls.metadata
        for table in metadata.sorted_tables:
            lines.append(f"TABLE {table.name}")
            for col in table.columns:
                nullable = "NULL" if col.nullable else "NOT NULL"
                pk = " PK" if col.primary_key else ""
                comment = f"  -- {col.comment}" if col.comment else ""
                lines.append(f"  {col.name} {col.type} {nullable}{pk}{comment}")
            # Foreign keys
            for fk in table.foreign_keys:
                lines.append(f"  FK {fk.parent.name} -> {fk.column}")
            lines.append("")
        return "\n".join(lines)

    @staticmethod
    def _describe_from_introspection(database_url: str) -> str:
        """Introspect a live database and build a text description."""
        engine = create_engine(database_url)
        inspector = inspect(engine)
        lines: list[str] = []

        for table_name in sorted(inspector.get_table_names()):
            lines.append(f"TABLE {table_name}")
            for col in inspector.get_columns(table_name):
                nullable = "NULL" if col.get("nullable") else "NOT NULL"
                comment = f"  -- {col['comment']}" if col.get("comment") else ""
                lines.append(f"  {col['name']} {col['type']} {nullable}{comment}")
            for fk in inspector.get_foreign_keys(table_name):
                constrained = ", ".join(fk["constrained_columns"])
                referred = f"{fk['referred_table']}.{', '.join(fk['referred_columns'])}"
                lines.append(f"  FK ({constrained}) -> {referred}")
            lines.append("")

        engine.dispose()
        return "\n".join(lines) if lines else "(no tables found)"
