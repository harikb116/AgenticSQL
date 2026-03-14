"""Tests for the schema registry."""

from __future__ import annotations

from pathlib import Path

from schemas.registry import SchemaRegistry


class TestSchemaRegistry:
    def test_discovers_example_schema(self, schemas_dir: Path) -> None:
        registry = SchemaRegistry(schemas_dir)
        names = registry.discover()
        assert "example_ecommerce" in names

    def test_get_returns_config(self, schemas_dir: Path) -> None:
        registry = SchemaRegistry(schemas_dir)
        registry.discover()
        cfg = registry.get("example_ecommerce")
        assert cfg.name == "example_ecommerce"
        assert cfg.read_only is True

    def test_get_models_module(self, schemas_dir: Path) -> None:
        registry = SchemaRegistry(schemas_dir)
        registry.discover()
        mod = registry.get_models_module("example_ecommerce")
        assert mod is not None
        assert hasattr(mod, "Base")
        assert hasattr(mod, "User")
        assert hasattr(mod, "Order")

    def test_schema_description_from_models(self, schemas_dir: Path) -> None:
        registry = SchemaRegistry(schemas_dir)
        registry.discover()
        desc = registry.get_schema_description("example_ecommerce")
        assert "TABLE users" in desc
        assert "TABLE orders" in desc
        assert "TABLE products" in desc

    def test_missing_schema_raises_keyerror(self, schemas_dir: Path) -> None:
        registry = SchemaRegistry(schemas_dir)
        registry.discover()
        import pytest

        with pytest.raises(KeyError):
            registry.get("nonexistent")
