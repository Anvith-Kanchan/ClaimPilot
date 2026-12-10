from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from claimpilot.infrastructure.queue import RedisStreamWorkflowQueue, SyncInProcessQueue


class RedisStub:
    def __init__(self):
        self.group_error = None
        self.pending = {"pending": 2}
        self.reads = []
        self.claimed = (b"0-0", [])
        self.added = []
        self.acks = []
        self.lengths = {}
        self.ping_ok = True

    def xgroup_create(self, *args, **kwargs):
        if self.group_error:
            raise self.group_error

    def xadd(self, stream, fields):
        self.added.append((stream, fields))
        return f"{len(self.added)}-0"

    def xautoclaim(self, *args, **kwargs):
        return self.claimed

    def xreadgroup(self, *args, **kwargs):
        return self.reads

    def xack(self, *args):
        self.acks.append(args)

    def xpending(self, *args):
        if isinstance(self.pending, Exception):
            raise self.pending
        return self.pending

    def xlen(self, stream):
        return self.lengths.get(stream, 4)

    def ping(self):
        return self.ping_ok


def test_sync_queue_fifo_and_health():
    queue = SyncInProcessQueue()
    queue.enqueue("job-1", {"a": 1})
    queue.enqueue("job-2")
    assert queue.depth() == 2
    assert [m.job_id for m in queue.consume("worker", count=1)] == ["job-1"]
    assert queue.depth() == 1
    assert queue.health()


def test_redis_queue_group_exists_and_enqueue_json():
    redis = RedisStub()
    redis.group_error = RuntimeError("BUSYGROUP Consumer Group already exists")
    queue = RedisStreamWorkflowQueue("redis://unused", client=redis)
    assert queue.enqueue("j1", {"attempt": 2}) == "1-0"
    assert json.loads(redis.added[0][1]["meta"]) == {"attempt": 2}


def test_redis_queue_reclaims_pending_and_normalizes_bytes():
    redis = RedisStub()
    redis.claimed = (b"6-0", [(b"7-0", {b"job_id": b"recovered"})], [])
    queue = RedisStreamWorkflowQueue("redis://unused", client=redis)
    assert queue.consume("worker") [0].job_id == "recovered"


def test_redis_queue_reads_new_entries_and_handles_missing_ids():
    redis = RedisStub()
    redis.reads = [("stream", [("8-0", {"job_id": "fresh"}), ("9-0", {})])]
    queue = RedisStreamWorkflowQueue("redis://unused", client=redis)
    assert [m.job_id for m in queue.consume("worker")] == ["fresh"]


def test_redis_queue_ack_dlq_and_metrics_depth():
    redis = RedisStub()
    queue = RedisStreamWorkflowQueue("redis://unused", client=redis)
    queue.ack("3-0")
    queue.dead_letter("j2", reason="x" * 1100, trace_id="t")
    assert redis.acks
    assert len(redis.added[-1][1]["reason"]) == 1000
    assert queue.depth() == 6
    assert queue.health()
    redis.ping_ok = False
    assert not queue.health()


def test_redis_queue_depth_fallback_on_pending_error():
    redis = RedisStub()
    redis.pending = RuntimeError("unavailable")
    queue = RedisStreamWorkflowQueue("redis://unused", client=redis)
    assert queue.depth() == 4


def test_worker_rejects_startup_without_redis():
    from claimpilot.worker import WorkflowWorker

    app = SimpleNamespace(settings=SimpleNamespace(redis_url=None))
    with pytest.raises(RuntimeError, match="Redis URL"):
        WorkflowWorker(app)


def test_worker_processes_job_and_records_audit_and_completion():
    from claimpilot.worker import WorkflowWorker

    class Repository:
        def __init__(self):
            self.job = {
                "id": "job-1",
                "claim_id": "claim-1",
                "trace_id": "trace-1",
                "workflow_id": "workflow-1",
                "run_id": "run-1",
                "payload": {"policy_id": "policy-1", "workflow_id": "workflow-1"},
                "attempt_count": 1,
                "max_attempts": 3,
            }
            self.audit = []
            self.updates = []

        def acquire_workflow_job_lease(self, job_id, **kwargs):
            assert job_id == "job-1"
            assert kwargs["worker_id"] == "unit-worker"
            return self.job

        def append_audit(self, **event):
            self.audit.append(event)

        def update_workflow_job(self, job_id, **updates):
            self.updates.append((job_id, updates))

        def get_claim(self, claim_id):
            return {"id": claim_id, "policy_id": "policy-1", "status": "PROCESSING"}

        def get_policy(self, policy_id):
            return {"id": policy_id}

        def get_workflow(self, workflow_id):
            return {"id": workflow_id}

        def list_documents(self, claim_id):
            return []

    class Queue:
        def __init__(self):
            self.acked = []

        def ack(self, stream_id):
            self.acked.append(stream_id)

        def dead_letter(self, job_id, *, reason, trace_id):
            raise AssertionError("Successful job must not enter the dead-letter queue.")

        def enqueue(self, job_id, payload=None):
            raise AssertionError("Successful job must not be retried.")

    class Engine:
        def execute_run(self, **kwargs):
            assert kwargs["claim"]["id"] == "claim-1"
            assert kwargs["policy"]["id"] == "policy-1"
            assert kwargs["workflow_row"]["id"] == "workflow-1"
            return {"id": "run-1", "status": "COMPLETED"}

    class Service:
        def __init__(self):
            self.applied = []

        def _apply_workflow_run_to_claim(self, **kwargs):
            self.applied.append(kwargs)

    class Metrics:
        def __init__(self):
            self.counts = []

        def inc(self, name):
            self.counts.append(name)

    repo = Repository()
    queue = Queue()
    service = Service()
    metrics = Metrics()
    app = SimpleNamespace(
        settings=SimpleNamespace(
            redis_url="redis://localhost:6379/0",
            worker_lease_seconds=30,
            worker_heartbeat_seconds=1,
        ),
        repo=repo,
        queue=queue,
        engine=Engine(),
        service=service,
        metrics=metrics,
    )
    worker = WorkflowWorker(app, worker_id="unit-worker")

    assert worker.process_message("stream-1", "job-1") is True
    assert queue.acked == ["stream-1"]
    assert service.applied[0]["run"]["status"] == "COMPLETED"
    assert [event["event_type"] for event in repo.audit] == [
        "WORKFLOW_JOB_LEASE_ACQUIRED",
        "WORKFLOW_JOB_COMPLETED",
    ]
    assert any(update.get("status") == "COMPLETED" for _, update in repo.updates)
    assert "workflow_jobs.completed" in metrics.counts
