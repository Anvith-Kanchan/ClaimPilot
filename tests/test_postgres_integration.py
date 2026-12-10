from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

pytestmark = [pytest.mark.postgres, pytest.mark.integration]
POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


@pytest.fixture
def postgres_db():
    if not POSTGRES_URL:
        pytest.skip("Set TEST_POSTGRES_URL to run PostgreSQL integration tests.")
    psycopg = pytest.importorskip("psycopg")
    from psycopg.conninfo import make_conninfo
    from claimpilot.infrastructure.db import Database
    from claimpilot.infrastructure.migrations import MigrationRunner

    schema = "claimpilot_test_" + uuid.uuid4().hex[:12]
    with psycopg.connect(POSTGRES_URL, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
    dsn = make_conninfo(POSTGRES_URL, options=f"-c search_path={schema}")
    db = Database(dsn, pool_min_size=1, pool_max_size=4)
    try:
        MigrationRunner(db, Path(__file__).resolve().parents[1] / "migrations").up()
        yield db
    finally:
        db.close()
        with psycopg.connect(POSTGRES_URL, autocommit=True) as conn:
            conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def test_postgres_migrations_reapply_and_rollback(postgres_db):
    from claimpilot.infrastructure.migrations import MigrationRunner

    runner = MigrationRunner(postgres_db, Path(__file__).resolve().parents[1] / "migrations")
    assert runner.up() == []
    assert runner.status()["applied_count"] == 2
    assert runner.rollback_last() == "002_workflow_jobs_and_vision"
    assert runner.up() == ["002_workflow_jobs_and_vision"]


def test_postgres_checksum_drift_is_detected(postgres_db):
    from claimpilot.infrastructure.migrations import MigrationChecksumError, MigrationRunner

    runner = MigrationRunner(postgres_db, Path(__file__).resolve().parents[1] / "migrations")
    postgres_db.execute(
        "UPDATE schema_migrations SET checksum = ? WHERE version = ?",
        ("0" * 64, "002_workflow_jobs_and_vision"),
    )
    with pytest.raises(MigrationChecksumError):
        runner.up()


def test_postgres_foreign_keys_and_idempotency_upsert(postgres_db):
    from claimpilot.infrastructure.repository import ClaimPilotRepository

    repo = ClaimPilotRepository(postgres_db)
    user = repo.create_user(
        email="pg-test@example.invalid", full_name="PG Test", phone="0000000000",
        password_hash="test-hash", role="CUSTOMER"
    )
    repo.save_idempotency_record(
        key="pg-idem", user_id=user["id"], request_path="/api/v1/claims",
        request_hash="hash-a", status_code=201, response={"claim_id": "clm-a"}
    )
    repo.save_idempotency_record(
        key="pg-idem", user_id=user["id"], request_path="/api/v1/claims",
        request_hash="hash-b", status_code=202, response={"claim_id": "clm-b"}
    )
    row = repo.get_idempotency_record("pg-idem", user["id"], "/api/v1/claims")
    assert row["request_hash"] == "hash-b"
    assert row["status_code"] == 202
    assert row["response"]["claim_id"] == "clm-b"
    with pytest.raises(Exception):
        postgres_db.execute(
            "INSERT INTO policies (id, policy_number, user_id, vehicle_reg_no, vehicle_make, vehicle_model, "
            "vehicle_year, engine_cc, chassis_no, coverage_type, idv_amount, status, valid_from, valid_to, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("bad-pol", "BAD", "missing-user", "XX00XX0000", "X", "Y", 2020, 1000, "chassis",
             "COMPREHENSIVE", "100000", "ACTIVE", "2026-01-01", "2027-01-01", "now"),
        )
