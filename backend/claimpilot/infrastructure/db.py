"""Database connection manager supporting SQLite (dev/test) and PostgreSQL (prod)."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class Database:
    """Thread-safe DB wrapper with consistent `?` placeholder syntax across SQLite & Postgres."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.is_postgres = database_url.startswith(("postgres://", "postgresql://"))
        self._lock = threading.RLock()
        self._sqlite_conn: sqlite3.Connection | None = None

        if not self.is_postgres:
            if database_url.startswith("sqlite:///"):
                db_path = database_url[len("sqlite:///") :]
            elif database_url.startswith("sqlite://"):
                db_path = database_url[len("sqlite://") :]
            else:
                db_path = database_url

            if db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            self._sqlite_conn = sqlite3.connect(
                db_path,
                check_same_thread=False,
                timeout=30.0,
            )
            self._sqlite_conn.row_factory = sqlite3.Row
            self._sqlite_conn.execute("PRAGMA foreign_keys = ON;")
            if db_path != ":memory:":
                self._sqlite_conn.execute("PRAGMA journal_mode = WAL;")

    def _adapt_sql(self, sql: str) -> str:
        if self.is_postgres:
            return sql.replace("?", "%s")
        return sql

    @contextmanager
    def connection(self) -> Iterator[Any]:
        if self.is_postgres:
            import psycopg2
            import psycopg2.extras

            conn = psycopg2.connect(self.database_url, cursor_factory=psycopg2.extras.RealDictCursor)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            assert self._sqlite_conn is not None
            with self._lock:
                try:
                    yield self._sqlite_conn
                    self._sqlite_conn.commit()
                except Exception:
                    self._sqlite_conn.rollback()
                    raise

    def run_migrations(self, migrations_dir: str | Path) -> None:
        mig_path = Path(migrations_dir)
        sql_files = sorted(mig_path.glob("*.sql"))
        for sql_file in sql_files:
            script = sql_file.read_text(encoding="utf-8")
            with self.connection() as conn:
                if self.is_postgres:
                    with conn.cursor() as cur:
                        cur.execute(script)
                else:
                    conn.executescript(script)

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        adapted = self._adapt_sql(sql)
        with self.connection() as conn:
            cur = conn.cursor()
            cur.execute(adapted, params)

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        adapted = self._adapt_sql(sql)
        with self.connection() as conn:
            cur = conn.cursor()
            cur.execute(adapted, params)
            row = cur.fetchone()
            return dict(row) if row is not None else None

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        adapted = self._adapt_sql(sql)
        with self.connection() as conn:
            cur = conn.cursor()
            cur.execute(adapted, params)
            return [dict(r) for r in cur.fetchall()]

    def close(self) -> None:
        if self._sqlite_conn is not None:
            with self._lock:
                self._sqlite_conn.close()
                self._sqlite_conn = None
