"""Checksummed, versioned SQL migration runner for SQLite and PostgreSQL."""

from __future__ import annotations

import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from claimpilot.infrastructure.db import Database


class MigrationError(RuntimeError):
    """Base migration failure."""


class MigrationChecksumError(MigrationError):
    """An applied migration changed after it was deployed."""


@dataclass(frozen=True)
class Migration:
    version: str
    up_path: Path
    down_path: Path | None
    checksum: str


class MigrationRunner:
    def __init__(self, db: "Database", migrations_dir: str | Path) -> None:
        self.db = db
        self.migrations_dir = Path(migrations_dir)

    def _ensure_table(self) -> None:
        self.db.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )

    def _discover(self) -> list[Migration]:
        result = []
        for up_path in sorted(self.migrations_dir.glob("*.up.sql")):
            version = up_path.name[: -len(".up.sql")]
            down_path = self.migrations_dir / f"{version}.down.sql"
            result.append(Migration(
                version=version,
                up_path=up_path,
                down_path=down_path if down_path.exists() else None,
                checksum=hashlib.sha256(up_path.read_bytes()).hexdigest(),
            ))
        return result

    def up(self) -> list[str]:
        self._ensure_table()
        applied = {
            row["version"]: row["checksum"]
            for row in self.db.fetchall("SELECT version, checksum FROM schema_migrations ORDER BY version")
        }
        newly_applied: list[str] = []
        for migration in self._discover():
            previous = applied.get(migration.version)
            if previous is not None:
                if previous != migration.checksum:
                    raise MigrationChecksumError(
                        f"Migration {migration.version} checksum mismatch: database={previous}, "
                        f"file={migration.checksum}. Restore the original file or add a new migration."
                    )
                continue
            with self.db.transaction():
                self.db.execute_script(migration.up_path.read_text(encoding="utf-8"))
                self.db.execute(
                    "INSERT INTO schema_migrations (version, checksum, applied_at) VALUES (?, ?, ?)",
                    (migration.version, migration.checksum, self._utc_now()),
                )
            newly_applied.append(migration.version)
        return newly_applied

    def status(self) -> dict[str, Any]:
        self._ensure_table()
        applied = {
            row["version"]: row
            for row in self.db.fetchall(
                "SELECT version, checksum, applied_at FROM schema_migrations ORDER BY version"
            )
        }
        items = []
        for migration in self._discover():
            row = applied.get(migration.version)
            state = "pending" if row is None else (
                "applied" if row["checksum"] == migration.checksum else "checksum_mismatch"
            )
            items.append({
                "version": migration.version,
                "state": state,
                "checksum": migration.checksum,
                "applied_at": row["applied_at"] if row else None,
            })
        return {"migrations": items, "applied_count": sum(x["state"] == "applied" for x in items)}

    def rollback_last(self) -> str | None:
        self._ensure_table()
        row = self.db.fetchone(
            "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1"
        )
        if not row:
            return None
        version = str(row["version"])
        migration = next((m for m in self._discover() if m.version == version), None)
        if migration is None or migration.down_path is None:
            raise MigrationError(f"No down migration is available for {version}.")
        with self.db.transaction():
            self.db.execute_script(migration.down_path.read_text(encoding="utf-8"))
            self.db.execute("DELETE FROM schema_migrations WHERE version = ?", (version,))
        return version

    @staticmethod
    def _utc_now() -> str:
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat()


def main(argv: list[str] | None = None) -> int:
    from claimpilot.config import Settings
    from claimpilot.infrastructure.db import Database

    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else "up"
    if command not in {"up", "status", "down"}:
        print("Usage: python -m claimpilot.infrastructure.migrations [up|status|down]")
        return 2
    settings = Settings()
    migrations_dir = Path(__file__).resolve().parents[3] / "migrations"
    db = Database(settings.database_url)
    try:
        runner = MigrationRunner(db, migrations_dir)
        if command == "up":
            print({"applied": runner.up()})
        elif command == "status":
            print(runner.status())
        else:
            print({"rolled_back": runner.rollback_last()})
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
