from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

import pytest
from werkzeug.test import Client

pytestmark = [pytest.mark.redis, pytest.mark.integration]
POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")
REDIS_URL = os.getenv("TEST_REDIS_URL")


@pytest.fixture
def redis_worker_context():
    if not POSTGRES_URL or not REDIS_URL:
        pytest.skip("Set TEST_POSTGRES_URL and TEST_REDIS_URL to run worker integration tests.")
    psycopg = pytest.importorskip("psycopg")
    redis_mod = pytest.importorskip("redis")
    from psycopg.conninfo import make_conninfo
    from claimpilot.api.http_app import ClaimPilotWSGIApp
    from claimpilot.config import Settings

    suffix = uuid.uuid4().hex[:12]
    schema = "claimpilot_worker_" + suffix
    stream = f"claimpilot:test:workflow:{suffix}"
    dlq = f"claimpilot:test:dlq:{suffix}"
    with psycopg.connect(POSTGRES_URL, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
    dsn = make_conninfo(POSTGRES_URL, options=f"-c search_path={schema}")
    settings = Settings(
        env="test",
        database_url=dsn,
        redis_url=REDIS_URL,
        execution_mode="async",
        redis_stream_name=stream,
        redis_consumer_group=f"workers-{suffix}",
        worker_lease_seconds=1,
        worker_heartbeat_seconds=1,
        seed_demo_data=True,
        frontend_dir=str(Path(__file__).resolve().parents[1] / "frontend"),
        jwt_secret="redis-worker-test-secret-32-bytes-long",
        retry_base_delay_sec=0,
    )
    app = ClaimPilotWSGIApp(settings)
    app.queue.dlq_name = dlq
    client = Client(app)
    redis_client = redis_mod.Redis.from_url(REDIS_URL, decode_responses=True)
    try:
        yield {"app": app, "client": client, "settings": settings, "redis": redis_client,
               "stream": stream, "dlq": dlq, "suffix": suffix}
    finally:
        app.db.close()
        redis_client.delete(stream, dlq)
        with psycopg.connect(POSTGRES_URL, autocommit=True) as conn:
            conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def submit_claim(client: Client) -> tuple[dict[str, str], dict]:
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "arjun.mehta@example.in", "password": "Customer@123"},
    )
    assert login.status_code == 200, login.get_data(as_text=True)
    headers = {"Authorization": f"Bearer {login.get_json()['access_token']}"}
    response = client.post(
        "/api/v1/claims",
        headers=headers,
        json={
            "policy_id": "pol_comp_zerodep_01",
            "incident_date": "2026-12-10",
            "incident_location": "Bengaluru",
            "incident_description": "Rear bumper damaged in a low-speed collision.",
            "damaged_zones": ["rear_bumper"],
            "language": "en",
        },
    )
    assert response.status_code == 202, response.get_data(as_text=True)
    body = response.get_json()
    assert body["run_status"] == "QUEUED"
    return headers, body


def test_redis_queue_worker_processes_async_claim(redis_worker_context):
    from claimpilot.worker import WorkflowWorker

    ctx = redis_worker_context
    headers, body = submit_claim(ctx["client"])
    job_id, claim_id = body["job"]["id"], body["claim"]["id"]
    worker = WorkflowWorker(ctx["app"], worker_id="integration-worker")
    assert worker.run_once(block_ms=100) == 1

    job_response = ctx["client"].get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert job_response.status_code == 200
    assert job_response.get_json()["job"]["status"] == "COMPLETED"
    claim_response = ctx["client"].get(f"/api/v1/claims/{claim_id}", headers=headers)
    assert claim_response.status_code == 200
    assert claim_response.get_json()["claim"]["status"] in {"DOCS_REQUIRED", "AWAITING_REVIEW"}
    events = ctx["client"].get(f"/api/v1/claims/{claim_id}/events", headers=headers)
    assert events.status_code == 200
    event_types = {event["event_type"] for event in events.get_json()["events"]}
    assert {"WORKFLOW_JOB_QUEUED", "WORKFLOW_JOB_LEASE_ACQUIRED", "WORKFLOW_JOB_COMPLETED"} <= event_types


def test_expired_worker_lease_is_reclaimed_and_completed_steps_are_not_reexecuted(redis_worker_context):
    from claimpilot.worker import WorkflowWorker

    ctx = redis_worker_context
    _, body = submit_claim(ctx["client"])
    job_id, run_id = body["job"]["id"], body["job"]["run_id"]
    app = ctx["app"]
    original = app.engine._run_single_step
    calls: dict[str, int] = {}
    crashed = {"done": False}

    def crash_once(*, run_id, step, tool_ctx):
        calls[step.id] = calls.get(step.id, 0) + 1
        if step.id == "policy_check" and not crashed["done"]:
            crashed["done"] = True
            raise KeyboardInterrupt("simulated worker interruption after the intake step")
        return original(run_id=run_id, step=step, tool_ctx=tool_ctx)

    app.engine._run_single_step = crash_once
    first = WorkflowWorker(app, worker_id="worker-before-crash")
    with pytest.raises(KeyboardInterrupt):
        first.run_once(block_ms=100)

    time.sleep(1.15)  # DB lease and Redis pending idle threshold both expire.
    app.engine._run_single_step = original
    second = WorkflowWorker(app, worker_id="worker-after-crash")
    assert second.run_once(block_ms=100) == 1

    job = app.repo.get_workflow_job(job_id)
    run = app.repo.get_workflow_run(run_id)
    assert job["status"] == "COMPLETED"
    assert run["status"] == "COMPLETED"
    assert calls.get("intake", 0) == 1
    events = app.repo.list_audit_events(body["claim"]["id"])
    assert any(e["event_type"] == "WORKFLOW_JOB_LEASE_ACQUIRED" for e in events)
    assert any(e["event_type"] == "WORKFLOW_WAVE_CHECKPOINTED" for e in events)


def test_permanently_failed_job_is_dead_lettered_with_audit(redis_worker_context):
    from claimpilot.worker import WorkflowWorker

    ctx = redis_worker_context
    _, body = submit_claim(ctx["client"])
    job_id, claim_id = body["job"]["id"], body["claim"]["id"]
    ctx["app"].repo.update_workflow_job(job_id, max_attempts=1)

    def always_fail(**kwargs):
        raise RuntimeError("synthetic permanent worker failure")

    ctx["app"].engine.execute_run = always_fail
    worker = WorkflowWorker(ctx["app"], worker_id="dead-letter-worker")
    assert worker.run_once(block_ms=100) == 1

    job = ctx["app"].repo.get_workflow_job(job_id)
    claim = ctx["app"].repo.get_claim(claim_id)
    assert job["status"] == "DEAD_LETTER"
    assert claim["status"] == "FAILED"
    assert ctx["redis"].xlen(ctx["dlq"]) == 1
    events = ctx["app"].repo.list_audit_events(claim_id)
    assert any(e["event_type"] == "WORKFLOW_JOB_DEAD_LETTERED" for e in events)
