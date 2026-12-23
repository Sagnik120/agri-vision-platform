"""
engine.py — one connection factory for SQLite (default) and PostgreSQL.

Why a thin adapter instead of an ORM rewrite: every query in the app is plain
SQL with `?` placeholders. The adapter keeps that SQL working on both engines:

  * DATABASE_URL unset            -> SQLite file (zero setup; tests, offline demo, edge box)
  * DATABASE_URL=postgresql://... -> PostgreSQL via psycopg 3 (multi-worker server, Neon/Supabase)

Differences handled here so callers do not care:
  * placeholder style   `?` -> `%s`
  * rows                both index (row[0]) and key (row["col"]) access
  * new ids             `insert_id(conn, sql, params, pk)` uses RETURNING on Postgres, lastrowid on SQLite
  * schema              schema.sql (SQLite) vs schema_pg.sql (Postgres), both idempotent

Timestamps are stored as UTC 'YYYY-MM-DD HH:MM:SS' text on both engines, so
string comparisons / parsing behave identically (see DESIGN.md).
"""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

_SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schema"
SQLITE_SCHEMA = _SCHEMA_DIR / "schema.sql"
PG_SCHEMA = _SCHEMA_DIR / "schema_pg.sql"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def backend() -> str:
    url = database_url()
    return "postgres" if url.startswith(("postgres://", "postgresql://")) else "sqlite"


def sqlite_path() -> Path:
    # Late import: tests monkeypatch farm_memory.DEFAULT_DB_PATH.
    from src.zone3_memory.db import farm_memory
    return Path(farm_memory.DEFAULT_DB_PATH)


# ---------------------------------------------------------------------------
# PostgreSQL wrapper
# ---------------------------------------------------------------------------

_QMARK = re.compile(r"\?")


class _Row(tuple):
    """Tuple that also supports row['col'] and dict(row), like sqlite3.Row."""

    _cols: tuple = ()

    def __new__(cls, values, cols):
        obj = super().__new__(cls, values)
        obj._cols = cols
        return obj

    def __getitem__(self, key):
        if isinstance(key, str):
            return tuple.__getitem__(self, self._cols.index(key))
        return tuple.__getitem__(self, key)

    def keys(self):
        return list(self._cols)


class _PgCursor:
    def __init__(self, cur):
        self._cur = cur
        self.lastrowid = None

    @property
    def rowcount(self):
        return self._cur.rowcount

    def _wrap(self, row):
        if row is None:
            return None
        cols = tuple(d.name for d in self._cur.description)
        return _Row(row, cols)

    def execute(self, sql, params=()):
        self._cur.execute(_QMARK.sub("%s", sql), tuple(params))
        return self

    def fetchone(self):
        return self._wrap(self._cur.fetchone())

    def fetchall(self):
        if self._cur.description is None:
            return []
        cols = tuple(d.name for d in self._cur.description)
        return [_Row(r, cols) for r in self._cur.fetchall()]


class _PgConnection:
    """Mimics the subset of sqlite3.Connection the app uses (execute, cursor, commit, `with`)."""

    backend = "postgres"

    def __init__(self, raw, release=None):
        self._raw = raw
        self._release = release or raw.close  # pooled: give back to the pool; else close the socket
        self.row_factory = None  # accepted and ignored (rows already support key access)

    def cursor(self):
        return _PgCursor(self._raw.cursor())

    def execute(self, sql, params=()):
        return self.cursor().execute(sql, params)

    def executescript(self, script: str):
        with self._raw.cursor() as cur:
            cur.execute(script)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        if self._raw.info.transaction_status != 0:  # not IDLE: never hand a half-done transaction to the pool
            self._raw.rollback()
        self._release()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        try:
            if exc_type is None:
                self._raw.commit()
            else:
                self._raw.rollback()
        finally:
            self._release()
        return False


class _SqliteConnection(sqlite3.Connection):
    """sqlite3 connection that closes on `with` exit (stdlib only commits) and has Row rows."""

    backend = "sqlite"

    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


_POOLS: dict = {}
_POOLS_LOCK = __import__("threading").Lock()


def _pool_enabled() -> bool:
    return os.environ.get("DB_POOL", "true").lower() not in ("0", "false", "no", "off")


def _pg_pool(url: str, opts: dict):
    """One connection pool per (process, url, schema). Opening a Postgres connection costs a TCP + auth
    round-trip (~ms); a chat request touches the DB ~5 times, so reusing connections matters (bench/README)."""
    key = (os.getpid(), url, opts.get("options"))
    pool = _POOLS.get(key)
    if pool is None:
        with _POOLS_LOCK:
            pool = _POOLS.get(key)
            if pool is None:
                from psycopg_pool import ConnectionPool
                pool = ConnectionPool(url, kwargs={"connect_timeout": 10, **opts}, min_size=1,
                                      max_size=int(os.environ.get("DB_POOL_MAX", "10")), timeout=15, open=True)
                _POOLS[key] = pool
    return pool


def close_pools() -> None:
    """Close every pool of this process (tests with per-test schemas; graceful shutdown)."""
    with _POOLS_LOCK:
        for key in [k for k in _POOLS if k[0] == os.getpid()]:
            _POOLS.pop(key).close()


def connect():
    if backend() == "postgres":
        import psycopg  # optional dependency, only needed when DATABASE_URL is Postgres

        schema = os.environ.get("DATABASE_SCHEMA", "").strip()  # optional: isolate tests / tenants
        opts = {"options": f"-csearch_path={schema}"} if re.fullmatch(r"[a-z_][a-z0-9_]*", schema) else {}
        if _pool_enabled():
            pool = _pg_pool(database_url(), opts)
            raw = pool.getconn()
            return _PgConnection(raw, release=lambda: pool.putconn(raw))
        return _PgConnection(psycopg.connect(database_url(), connect_timeout=10, **opts))
    path = sqlite_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, factory=_SqliteConnection, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def insert_id(conn, sql: str, params: tuple, pk: str) -> int:
    """Run an INSERT and return the new primary key on either engine."""
    if getattr(conn, "backend", "sqlite") == "postgres":
        row = conn.execute(sql.rstrip().rstrip(";") + f" RETURNING {pk}", params).fetchone()
        return int(row[0])
    return int(conn.execute(sql, params).lastrowid)


def init_schema() -> None:
    schema = PG_SCHEMA if backend() == "postgres" else SQLITE_SCHEMA
    with connect() as conn:
        conn.executescript(schema.read_text(encoding="utf-8"))
        conn.execute(
            "INSERT INTO farm (farm_id, farmer_name, location) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
            ("FARM-001", "Demo Farmer", "Demo Village"),
        )


def describe() -> str:
    if backend() == "postgres":
        return re.sub(r"//[^@/]*@", "//***@", database_url())  # never log credentials
    return f"sqlite:///{sqlite_path()}"
