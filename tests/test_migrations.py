from __future__ import annotations

import pytest

from claimpilot.infrastructure.db import Database
from claimpilot.infrastructure.migrations import MigrationChecksumError, MigrationRunner


def test_versioned_migrations_are_idempotent_and_rollback(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "001_example.up.sql").write_text(
        "CREATE TABLE example (id TEXT PRIMARY KEY);", encoding="utf-8"
    )
    (migrations / "001_example.down.sql").write_text(
        "DROP TABLE IF EXISTS example;", encoding="utf-8"
    )
    db = Database(f"sqlite:///{tmp_path / 'test.db'}")
    try:
        runner = MigrationRunner(db, migrations)
        assert runner.up() == ["001_example"]
        assert runner.up() == []
        assert runner.status()["applied_count"] == 1
        assert runner.rollback_last() == "001_example"
        assert runner.status()["applied_count"] == 0
        assert runner.up() == ["001_example"]
    finally:
        db.close()


def test_applied_migration_checksum_mismatch_fails_fast(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    up = migrations / "001_example.up.sql"
    up.write_text("CREATE TABLE example (id TEXT PRIMARY KEY);", encoding="utf-8")
    (migrations / "001_example.down.sql").write_text("DROP TABLE IF EXISTS example;", encoding="utf-8")
    db = Database(f"sqlite:///{tmp_path / 'test.db'}")
    try:
        runner = MigrationRunner(db, migrations)
        runner.up()
        up.write_text("CREATE TABLE example (id TEXT PRIMARY KEY, value TEXT);", encoding="utf-8")
        with pytest.raises(MigrationChecksumError):
            runner.up()
    finally:
        db.close()


def test_database_transaction_rolls_back_nested_operations(tmp_path):
    db = Database(f"sqlite:///{tmp_path / 'tx.db'}")
    try:
        db.execute("CREATE TABLE tx_items (id TEXT PRIMARY KEY)")
        with pytest.raises(RuntimeError):
            with db.transaction():
                db.execute("INSERT INTO tx_items (id) VALUES (?)", ("one",))
                db.execute("INSERT INTO tx_items (id) VALUES (?)", ("two",))
                raise RuntimeError("force rollback")
        assert db.fetchall("SELECT id FROM tx_items") == []
    finally:
        db.close()
