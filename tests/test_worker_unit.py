from __future__ import annotations

import json
from typing import Any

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
