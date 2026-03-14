"""Tests for the FastAPI routes."""

from __future__ import annotations

from fastapi.testclient import TestClient

from agentic_sql.api.app import app

client = TestClient(app)


class TestHealthEndpoint:
    def test_health_returns_ok(self) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestSchemasEndpoint:
    def test_lists_schemas(self) -> None:
        resp = client.get("/schemas")
        assert resp.status_code == 200
        data = resp.json()
        assert "schemas" in data
        assert isinstance(data["schemas"], list)
        # The example_ecommerce schema should be discovered
        assert "example_ecommerce" in data["schemas"]
