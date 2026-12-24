"""Shared fixtures. With DATABASE_URL=postgresql://... the whole suite runs against Postgres:
each test gets its own new, empty schema (via DATABASE_SCHEMA), so tests stay as isolated
as their per-test SQLite files and nothing existing is ever dropped."""

import uuid

import pytest

from src.zone3_memory.db import engine


@pytest.fixture(autouse=True)
def _isolated_postgres_schema(monkeypatch):
    if engine.backend() == "postgres":
        schema = f"t_{uuid.uuid4().hex[:12]}"
        monkeypatch.delenv("DATABASE_SCHEMA", raising=False)
        with engine.connect() as conn:
            conn.execute(f"CREATE SCHEMA {schema}")
        monkeypatch.setenv("DATABASE_SCHEMA", schema)
        engine.init_schema()
    yield
    engine.close_pools()


@pytest.fixture(autouse=True)
def _no_public_mandi_api(monkeypatch):
    """Tests never call data.gov.in: no own key, and the public sample key is switched off."""
    monkeypatch.delenv("DATA_GOV_IN_API_KEY", raising=False)
    monkeypatch.setenv("DATA_GOV_IN_PUBLIC_SAMPLE", "false")
