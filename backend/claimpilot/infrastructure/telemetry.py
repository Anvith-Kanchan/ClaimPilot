"""Structured JSON logging and in-process Prometheus-compatible metrics."""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def new_trace_id() -> str:
    return f"trc_{uuid.uuid4().hex[:16]}"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": utc_now_iso(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def get_logger(name: str = "claimpilot") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


class MetricsRegistry:
    """Thread-safe counters and latency summaries exportable as JSON or Prometheus text."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._latency_sum_ms: dict[str, float] = defaultdict(float)
        self._latency_count: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, float] = {}
        self._started_at = time.time()

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] += amount

    def observe_ms(self, name: str, duration_ms: float) -> None:
        with self._lock:
            self._latency_sum_ms[name] += float(duration_ms)
            self._latency_count[name] += 1

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self._gauges[name] = float(value)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            latencies = {}
            for k, count in self._latency_count.items():
                latencies[k] = {
                    "count": count,
                    "avg_ms": round(self._latency_sum_ms[k] / count, 2) if count else 0.0,
                }
            return {
                "uptime_sec": round(time.time() - self._started_at, 1),
                "counters": dict(self._counters),
                "gauges": dict(self._gauges),
                "latencies": latencies,
            }

    def to_prometheus(self) -> str:
        snap = self.snapshot()
        lines = [
            "# HELP claimpilot_uptime_seconds Application uptime in seconds",
            "# TYPE claimpilot_uptime_seconds gauge",
            f"claimpilot_uptime_seconds {snap['uptime_sec']}",
        ]
        for k, v in sorted(snap["counters"].items()):
            metric = f"claimpilot_{k.replace('.', '_').replace('-', '_')}"
            lines.append(f"# TYPE {metric} counter")
            lines.append(f"{metric} {v}")
        for k, value in sorted(snap["gauges"].items()):
            metric = f"claimpilot_{k.replace('.', '_').replace('-', '_')}"
            lines.append(f"# TYPE {metric} gauge")
            lines.append(f"{metric} {value}")
        for k, stats in sorted(snap["latencies"].items()):
            metric = f"claimpilot_{k.replace('.', '_').replace('-', '_')}_avg_ms"
            lines.append(f"# TYPE {metric} gauge")
            lines.append(f"{metric} {stats['avg_ms']}")
        return "\n".join(lines) + "\n"
