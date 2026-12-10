"""Workflow queue adapters: Redis Streams for distributed execution and an in-process fallback."""

from __future__ import annotations

import json
import threading
from collections import deque
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class QueueMessage:
    stream_id: str
    job_id: str


class WorkflowQueue(Protocol):
    def enqueue(self, job_id: str, payload: dict[str, Any] | None = None) -> str: ...
    def consume(self, consumer: str, *, count: int = 1, block_ms: int = 5000) -> list[QueueMessage]: ...
    def ack(self, stream_id: str) -> None: ...
    def dead_letter(self, job_id: str, *, reason: str, trace_id: str) -> None: ...
    def depth(self) -> int: ...
    def health(self) -> bool: ...


class SyncInProcessQueue:
    """Zero-service queue used by SQLite and synchronous local development."""

    def __init__(self) -> None:
        self._items: deque[QueueMessage] = deque()
        self._lock = threading.Lock()
        self._next_id = 0

    def enqueue(self, job_id: str, payload: dict[str, Any] | None = None) -> str:
        with self._lock:
            self._next_id += 1
            stream_id = f"sync-{self._next_id}"
            self._items.append(QueueMessage(stream_id, job_id))
            return stream_id

    def consume(self, consumer: str, *, count: int = 1, block_ms: int = 0) -> list[QueueMessage]:
        del consumer, block_ms
        with self._lock:
            items = [self._items.popleft() for _ in range(min(count, len(self._items)))]
        return items

    def ack(self, stream_id: str) -> None:
        del stream_id

    def dead_letter(self, job_id: str, *, reason: str, trace_id: str) -> None:
        del job_id, reason, trace_id

    def depth(self) -> int:
        with self._lock:
            return len(self._items)

    def health(self) -> bool:
        return True


class RedisStreamWorkflowQueue:
    """Redis Streams queue with consumer groups and stalled-message reclamation."""

    def __init__(
        self,
        redis_url: str,
        *,
        stream_name: str = "claimpilot:workflow:jobs",
        consumer_group: str = "claimpilot-workers",
        min_idle_ms: int = 90_000,
        dead_letter_stream: str = "claimpilot:workflows:dlq",
        client: Any | None = None,
    ) -> None:
        if client is None:
            try:
                import redis
            except ImportError as exc:  # pragma: no cover
                raise RuntimeError("Redis queue requires redis>=5.0.") from exc
            client = redis.Redis.from_url(redis_url, decode_responses=True)
        self.client: Any = client
        self.stream_name = stream_name
        self.consumer_group = consumer_group
        self.dlq_name = dead_letter_stream
        self.min_idle_ms = min_idle_ms
        try:
            self.client.xgroup_create(self.stream_name, self.consumer_group, id="0-0", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def enqueue(self, job_id: str, payload: dict[str, Any] | None = None) -> str:
        fields = {"job_id": job_id}
        if payload:
            fields["meta"] = json.dumps(payload, separators=(",", ":"), default=str)
        return str(self.client.xadd(self.stream_name, fields))

    @staticmethod
    def _normalise(entries: Any) -> list[QueueMessage]:
        messages = []
        for stream_id, fields in entries or []:
            if isinstance(stream_id, bytes):
                stream_id = stream_id.decode("utf-8")
            if isinstance(fields, dict):
                value = fields.get("job_id") or fields.get(b"job_id")
            else:
                value = None
            if isinstance(value, bytes):
                value = value.decode("utf-8")
            if value:
                messages.append(QueueMessage(str(stream_id), str(value)))
        return messages

    def consume(self, consumer: str, *, count: int = 1, block_ms: int = 5000) -> list[QueueMessage]:
        # First reclaim pending messages whose Redis idle time indicates a worker loss.
        reclaimed = self.client.xautoclaim(
            self.stream_name,
            self.consumer_group,
            consumer,
            min_idle_time=self.min_idle_ms,
            start_id="0-0",
            count=count,
        )
        reclaimed_entries = reclaimed[1] if isinstance(reclaimed, (tuple, list)) and len(reclaimed) > 1 else []
        if reclaimed_entries:
            return self._normalise(reclaimed_entries)

        response = self.client.xreadgroup(
            self.consumer_group,
            consumer,
            {self.stream_name: ">"},
            count=count,
            block=block_ms,
        )
        entries: list[Any] = []
        for _, batch in response or []:
            entries.extend(batch)
        return self._normalise(entries)

    def ack(self, stream_id: str) -> None:
        self.client.xack(self.stream_name, self.consumer_group, stream_id)

    def dead_letter(self, job_id: str, *, reason: str, trace_id: str) -> None:
        self.client.xadd(
            self.dlq_name,
            {"job_id": job_id, "reason": reason[:1000], "trace_id": trace_id},
        )

    def depth(self) -> int:
        try:
            pending = self.client.xpending(self.stream_name, self.consumer_group)
            pending_count = int(pending.get("pending", 0)) if isinstance(pending, dict) else 0
            return int(self.client.xlen(self.stream_name)) + pending_count
        except Exception:
            return int(self.client.xlen(self.stream_name))

    def dead_letter_depth(self) -> int:
        return int(self.client.xlen(self.dlq_name))

    def health(self) -> bool:
        try:
            return bool(self.client.ping())
        except Exception:
            return False
