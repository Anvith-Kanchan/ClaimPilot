"""SQLite/PostgreSQL database abstraction with pooling and explicit transactions."""

from __future__ import annotations

import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class Database:
    """Database wrapper preserving the zero-service SQLite test path.

    PostgreSQL connections use psycopg 3 and psycopg_pool. A thread-local active
    connection makes repository calls participate in an outer transaction.
    Calls outside an explicit transaction retain commit-per-operation behaviour.
    """

    def __init__(
        self,
        database_url: str,
        *,
        pool_min_size: int | None = None,
        pool_max_size: int | None = None,
    ) -> None:
        self.database_url = database_url
        self.is_postgres = database_url.startswith(("postgres://", "postgresql://"))
        self._lock = threading.RLock()
        self._local = threading.local()
        self._sqlite_conn: sqlite3.Connection | None = None
        self._pool: Any = None

        if self.is_postgres:
            try:
                from psycopg.rows import dict_row
                from psycopg_pool import ConnectionPool
            except ImportError as exc:  # pragma: no cover
                raise RuntimeError(
                    "PostgreSQL support requires psycopg[binary,pool]. Install runtime dependencies."
                ) from exc
            self._pool = ConnectionPool(
                conninfo=database_url,
                min_size=pool_min_size if pool_min_size is not None else int(os.getenv("CLAIMPILOT_DB_POOL_MIN_SIZE", "1")),
                max_size=pool_max_size if pool_max_size is not None else int(os.getenv("CLAIMPILOT_DB_POOL_MAX_SIZE", "10")),
                kwargs={"row_factory": dict_row},
                open=True,
            )
            self._pool.wait(timeout=float(os.getenv("CLAIMPILOT_DB_POOL_WAIT_SECONDS", "10")))
        else:
            if database_url.startswith("sqlite:///"):
                db_path = database_url[len("sqlite:///") :]
            elif database_url.startswith("sqlite://"):
                db_path = database_url[len("sqlite://") :]
            else:
                db_path = database_url
            if db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            self._sqlite_conn = sqlite3.connect(db_path, check_same_thread=False, timeout=30.0)
            self._sqlite_conn.row_factory = sqlite3.Row
            self._sqlite_conn.execute("PRAGMA foreign_keys = ON;")
            if db_path != ":memory:":
                self._sqlite_conn.execute("PRAGMA journal_mode = WAL;")

    def _adapt_sql(self, sql: str) -> str:
        if not self.is_postgres:
            return sql
        # Translate qmark placeholders without touching quoted string literals.
        out: list[str] = []
        quote: str | None = None
        i = 0
        while i < len(sql):
            char = sql[i]
            if quote:
                out.append(char)
                if char == quote:
                    if i + 1 < len(sql) and sql[i + 1] == quote:
                        out.append(sql[i + 1])
                        i += 1
                    else:
                        quote = None
            elif char in ("'", '"'):
                quote = char
                out.append(char)
            elif char == "?":
                out.append("%s")
            else:
                out.append(char)
            i += 1
        return "".join(out)

    @contextmanager
    def connection(self) -> Iterator[Any]:
        active = getattr(self._local, "connection", None)
        if active is not None:
            yield active
            return
        if self.is_postgres:
            with self._pool.connection() as conn:
                yield conn
            return
        assert self._sqlite_conn is not None
        with self._lock:
            try:
                yield self._sqlite_conn
                self._sqlite_conn.commit()
            except Exception:
                self._sqlite_conn.rollback()
                raise

    @contextmanager
    def transaction(self, *, immediate: bool = True) -> Iterator[Any]:
        """Execute nested Database calls on one atomic connection."""
        active = getattr(self._local, "connection", None)
        if active is not None:
            yield active
            return
        if self.is_postgres:
            with self._pool.connection() as conn:
                self._local.connection = conn
                try:
                    yield conn
                except Exception:
                    conn.rollback()
                    raise
                finally:
                    del self._local.connection
            return
        assert self._sqlite_conn is not None
        with self._lock:
            conn = self._sqlite_conn
            try:
                conn.execute("BEGIN IMMEDIATE;" if immediate else "BEGIN;")
                self._local.connection = conn
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                if hasattr(self._local, "connection"):
                    del self._local.connection

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        with self.connection() as conn:
            conn.execute(self._adapt_sql(sql), params)

    def execute_script(self, script: str) -> None:
        """Execute a portable semicolon-delimited migration inside a transaction."""
        with self.transaction():
            for raw_statement in script.split(";"):
                statement = re.sub(r"(?m)^\\s*--[^\\n]*(?:\\n|$)", "", raw_statement).strip()
                if statement:
                    with self.connection() as conn:
                        conn.execute(statement)

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(self._adapt_sql(sql), params).fetchone()
            return dict(row) if row is not None else None

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(self._adapt_sql(sql), params).fetchall()
            return [dict(row) for row in rows]

    def ping(self) -> bool:
        try:
            row = self.fetchone("SELECT 1 AS ok")
            return bool(row and int(row["ok"]) == 1)
        except Exception:
            return False

    def run_migrations(self, migrations_dir: str | Path) -> None:
        from claimpilot.infrastructure.migrations import MigrationRunner
        MigrationRunner(self, migrations_dir).up()

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None
        if self._sqlite_conn is not None:
            with self._lock:
                self._sqlite_conn.close()
                self._sqlite_conn = None
