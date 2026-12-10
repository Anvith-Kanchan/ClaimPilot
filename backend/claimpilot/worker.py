"""Dedicated durable Redis Streams workflow worker.

Run with: PYTHONPATH=backend python -m claimpilot.worker
"""

from __future__ import annotations

import argparse
import signal
import threading
import time
import uuid
from typing import Any

from claimpilot.api.http_app import ClaimPilotWSGIApp
from claimpilot.config import Settings
from claimpilot.infrastructure.telemetry import get_logger

logger = get_logger("claimpilot.worker")


class WorkflowWorker:
    def __init__(self, app: ClaimPilotWSGIApp, *, worker_id: str | None = None) -> None:
        if not app.settings.redis_url:
            raise RuntimeError("A Redis URL is required to run the distributed worker.")
        self.app = app
        self.repo = app.repo
        self.queue = app.queue
        self.worker_id = worker_id or f"worker-{uuid.uuid4().hex[:10]}"
        self.stop_event = threading.Event()

    def _heartbeat(self, job_id: str, done: threading.Event) -> None:
        interval = max(1, self.app.settings.worker_heartbeat_seconds)
        while not done.wait(interval):
            ok = self.repo.renew_workflow_job_lease(
                job_id,
                worker_id=self.worker_id,
                lease_seconds=self.app.settings.worker_lease_seconds,
            )
            if not ok:
                logger.warning("Workflow job lease renewal failed", extra={"extra_fields": {"job_id": job_id}})
                return

    def _mark_dead_letter(self, job: dict[str, Any], reason: str) -> None:
        job_id = job["id"]
        claim_id = job["claim_id"]
        trace_id = job["trace_id"]
        self.repo.update_workflow_job(
            job_id, status="DEAD_LETTER", last_error=reason[:1000],
            lease_owner=None, lease_expires_at=None,
        )
        claim = self.repo.get_claim(claim_id)
        if claim and claim["status"] not in ("APPROVED", "REJECTED"):
            self.repo.update_claim(claim_id, {"status": "FAILED"})
        self.repo.append_audit(
            claim_id=claim_id,
            actor_id=None,
            actor_role="SYSTEM",
            event_type="WORKFLOW_JOB_DEAD_LETTERED",
            payload={"job_id": job_id, "reason": reason[:1000]},
            trace_id=trace_id,
        )
        self.queue.dead_letter(job_id, reason=reason, trace_id=trace_id)
        self.app.metrics.inc("workflow_jobs.dead_lettered")

    def process_message(self, stream_id: str, job_id: str) -> bool:
        job = self.repo.acquire_workflow_job_lease(
            job_id,
            worker_id=self.worker_id,
            lease_seconds=self.app.settings.worker_lease_seconds,
        )
        if not job:
            self.queue.ack(stream_id)
            return False

        trace_id = job["trace_id"]
        prior_owner = job.get("_previous_lease_owner")
        self.repo.append_audit(
            claim_id=job["claim_id"],
            actor_id=None,
            actor_role="SYSTEM",
            event_type="WORKFLOW_JOB_LEASE_ACQUIRED",
            payload={"job_id": job_id, "worker_id": self.worker_id, "previous_owner": prior_owner},
            trace_id=trace_id,
        )
        self.repo.update_workflow_job(job_id, status="RUNNING")
        stop_heartbeat = threading.Event()
        heartbeat = threading.Thread(
            target=self._heartbeat, args=(job_id, stop_heartbeat), daemon=True
        )
        heartbeat.start()
        started = time.perf_counter()
        try:
            payload = job.get("payload") or {}
            claim = self.repo.get_claim(job["claim_id"])
            policy_id = payload.get("policy_id") or (claim or {}).get("policy_id")
            workflow_id = payload.get("workflow_id") or job.get("workflow_id")
            if not isinstance(policy_id, str) or not isinstance(workflow_id, str):
                raise RuntimeError("Workflow job is missing a valid policy or workflow identifier.")
            policy = self.repo.get_policy(policy_id)
            workflow = self.repo.get_workflow(workflow_id)
            if not claim or not policy or not workflow:
                raise RuntimeError("Workflow job references missing claim, policy or workflow.")
            run = self.app.engine.execute_run(
                claim=claim,
                policy=policy,
                documents=self.repo.list_documents(claim["id"]),
                workflow_row=workflow,
                trace_id=trace_id,
                simulate_failures=payload.get("simulate_failures"),
                resume_from_run_id=payload.get("resume_from_run_id"),
                run_id=job["run_id"],
            )
            self.app.service._apply_workflow_run_to_claim(claim=claim, run=run, trace_id=trace_id)
            if run.get("status") == "FAILED":
                raise RuntimeError(run.get("error_message") or "Workflow execution failed.")
            self.repo.update_workflow_job(
                job_id, status="COMPLETED", run_id=run["id"],
                lease_owner=None, lease_expires_at=None,
            )
            self.repo.append_audit(
                claim_id=claim["id"],
                actor_id=None,
                actor_role="SYSTEM",
                event_type="WORKFLOW_JOB_COMPLETED",
                payload={"job_id": job_id, "run_id": run["id"], "elapsed_ms": int((time.perf_counter() - started) * 1000)},
                trace_id=trace_id,
            )
            self.app.metrics.inc("workflow_jobs.completed")
            self.queue.ack(stream_id)
            return True
        except Exception as exc:
            attempts = int(job.get("attempt_count") or 1)
            max_attempts = int(job.get("max_attempts") or 5)
            reason = f"{type(exc).__name__}: {exc}"
            if attempts >= max_attempts:
                self._mark_dead_letter(job, reason)
            else:
                self.repo.update_workflow_job(
                    job_id, status="RETRY_SCHEDULED", last_error=reason[:1000],
                    lease_owner=None, lease_expires_at=None,
                )
                self.repo.append_audit(
                    claim_id=job["claim_id"],
                    actor_id=None,
                    actor_role="SYSTEM",
                    event_type="WORKFLOW_JOB_RETRY_SCHEDULED",
                    payload={"job_id": job_id, "attempt": attempts, "max_attempts": max_attempts, "error": reason[:500]},
                    trace_id=trace_id,
                )
                self.app.metrics.inc("workflow_jobs.retried")
                time.sleep(min(2 ** max(attempts - 1, 0), 5))
                self.queue.enqueue(job_id, {"retry": attempts})
            self.queue.ack(stream_id)
            return False
        finally:
            stop_heartbeat.set()
            heartbeat.join(timeout=1.0)

    def run_once(self, *, block_ms: int = 5000) -> int:
        messages = self.queue.consume(self.worker_id, count=1, block_ms=block_ms)
        processed = 0
        for message in messages:
            self.process_message(message.stream_id, message.job_id)
            processed += 1
        return processed

    def run_forever(self) -> None:
        logger.info("Workflow worker started", extra={"extra_fields": {"worker_id": self.worker_id}})
        while not self.stop_event.is_set():
            self.run_once(block_ms=3000)
        logger.info("Workflow worker stopped", extra={"extra_fields": {"worker_id": self.worker_id}})

    def stop(self) -> None:
        self.stop_event.set()


def main() -> int:
    parser = argparse.ArgumentParser(description="ClaimPilot Redis Streams workflow worker")
    parser.add_argument("--worker-id", default=None)
    args = parser.parse_args()
    app = ClaimPilotWSGIApp(Settings())
    worker = WorkflowWorker(app, worker_id=args.worker_id)
    signal.signal(signal.SIGTERM, lambda *_: worker.stop())
    signal.signal(signal.SIGINT, lambda *_: worker.stop())
    try:
        worker.run_forever()
    finally:
        app.db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
