"""Resilient DAG workflow execution engine with parallel waves, exponential backoff, and resume."""

from __future__ import annotations

import copy
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal
from typing import Any

from claimpilot.agents.tools import TOOL_REGISTRY, TOOL_STATE_KEYS, ToolContext
from claimpilot.config import Settings
from claimpilot.domain.enums import StepStatus, WorkflowRunStatus
from claimpilot.domain.exceptions import PermanentToolError, TransientToolError
from claimpilot.domain.schemas import WorkflowCondition, WorkflowSpec, WorkflowStepSpec
from claimpilot.infrastructure.repository import ClaimPilotRepository
from claimpilot.infrastructure.telemetry import MetricsRegistry, get_logger
from claimpilot.workflows.compiler import validate_workflow_spec

logger = get_logger("claimpilot.workflow_engine")


def _resolve_field(context: dict[str, Any], dot_path: str) -> Any:
    current: Any = context
    for part in dot_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _to_decimal_if_numeric(val: Any) -> Decimal | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, Decimal):
        return val
    if isinstance(val, (int, float)):
        return Decimal(str(val))
    if isinstance(val, str):
        try:
            return Decimal(val.strip())
        except Exception:
            return None
    return None


def evaluate_condition(condition: WorkflowCondition | None, context: dict[str, Any]) -> bool:
    if condition is None:
        return True
    actual = _resolve_field(context, condition.field)
    expected = condition.value
    op = condition.operator

    if op == "==":
        a_num, e_num = _to_decimal_if_numeric(actual), _to_decimal_if_numeric(expected)
        if a_num is not None and e_num is not None:
            return a_num == e_num
        return actual == expected
    if op == "!=":
        a_num, e_num = _to_decimal_if_numeric(actual), _to_decimal_if_numeric(expected)
        if a_num is not None and e_num is not None:
            return a_num != e_num
        return actual != expected
    if op == "in":
        return actual in (expected if isinstance(expected, (list, tuple, set, str)) else [expected])
    if op == "not_in":
        return actual not in (expected if isinstance(expected, (list, tuple, set, str)) else [expected])

    a_num = _to_decimal_if_numeric(actual)
    e_num = _to_decimal_if_numeric(expected)
    if a_num is None or e_num is None:
        return False
    if op == ">":
        return a_num > e_num
    if op == ">=":
        return a_num >= e_num
    if op == "<":
        return a_num < e_num
    if op == "<=":
        return a_num <= e_num
    return False


class WorkflowEngine:
    def __init__(
        self,
        repo: ClaimPilotRepository,
        settings: Settings,
        metrics: MetricsRegistry | None = None,
    ) -> None:
        self.repo = repo
        self.settings = settings
        self.metrics = metrics or MetricsRegistry()

    def _run_single_step(
        self,
        *,
        run_id: str,
        step: WorkflowStepSpec,
        tool_ctx: ToolContext,
    ) -> tuple[str, str, dict[str, Any] | None, str | None]:
        """Execute a single step with retry + exponential backoff. Returns (step_id, state_key, output, error)."""
        state_key = TOOL_STATE_KEYS.get(step.tool, step.id)
        if not evaluate_condition(step.condition, tool_ctx.step_outputs):
            self.repo.record_step_run(
                run_id=run_id,
                step_id=step.id,
                tool_name=step.tool,
                attempt_count=0,
                status=StepStatus.SKIPPED.value,
                input_data=step.params,
                output_data={"skipped_reason": "condition_false"},
                duration_ms=0,
            )
            return step.id, state_key, None, None

        tool_fn = TOOL_REGISTRY[step.tool]
        max_attempts = step.retry_policy.max_attempts
        backoff = step.retry_policy.backoff_multiplier
        last_error: str | None = None
        attempts_used = 0
        total_t0 = time.perf_counter()

        for attempt in range(1, max_attempts + 1):
            attempts_used = attempt
            t0 = time.perf_counter()
            try:
                output = tool_fn(tool_ctx, step.params)
                elapsed_ms = int((time.perf_counter() - total_t0) * 1000)
                conf = output.get("confidence") if isinstance(output, dict) else None
                if conf is None and isinstance(output, dict):
                    conf = output.get("overall_confidence")
                self.repo.record_step_run(
                    run_id=run_id,
                    step_id=step.id,
                    tool_name=step.tool,
                    attempt_count=attempts_used,
                    status=StepStatus.COMPLETED.value,
                    input_data=step.params,
                    output_data=output,
                    confidence_score=float(conf) if conf is not None else None,
                    duration_ms=elapsed_ms,
                )
                self.metrics.inc(f"workflow_step.{step.tool}.completed")
                self.metrics.observe_ms(f"workflow_step.{step.tool}", int((time.perf_counter() - t0) * 1000))
                return step.id, state_key, output, None
            except TransientToolError as exc:
                last_error = exc.message
                self.metrics.inc(f"workflow_step.{step.tool}.transient_error")
                if attempt < max_attempts:
                    delay = self.settings.retry_base_delay_sec * (backoff ** (attempt - 1))
                    if delay > 0:
                        time.sleep(min(delay, 0.5))
            except PermanentToolError as exc:
                last_error = exc.message
                self.metrics.inc(f"workflow_step.{step.tool}.permanent_error")
                break
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                self.metrics.inc(f"workflow_step.{step.tool}.error")
                break

        total_elapsed_ms = int((time.perf_counter() - total_t0) * 1000)
        self.repo.record_step_run(
            run_id=run_id,
            step_id=step.id,
            tool_name=step.tool,
            attempt_count=attempts_used,
            status=StepStatus.FAILED.value,
            input_data=step.params,
            error_message=last_error or "Unknown step execution error",
            duration_ms=total_elapsed_ms,
        )
        return step.id, state_key, None, last_error or "Unknown step execution error"

    def execute_run(
        self,
        *,
        claim: dict[str, Any],
        policy: dict[str, Any],
        documents: list[dict[str, Any]],
        workflow_row: dict[str, Any],
        trace_id: str,
        simulate_failures: dict[str, int] | None = None,
        resume_from_run_id: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        spec = WorkflowSpec.model_validate(workflow_row["spec"])
        waves = validate_workflow_spec(spec)

        initial_state: dict[str, Any] = {}
        completed_steps: set[str] = set()
        if run_id:
            run = self.repo.get_workflow_run(run_id)
            if not run:
                raise ValueError(f"Workflow run {run_id} does not exist.")
            initial_state = copy.deepcopy(run.get("context") or {})
            step_specs = {step.id: step for step in spec.steps}
            for sr in self.repo.list_step_runs(run_id):
                if sr["status"] == StepStatus.COMPLETED.value:
                    completed_steps.add(sr["step_id"])
                    # Rehydrate a completed step whose row was persisted before a crash
                    # interrupted the parallel-wave context checkpoint.
                    step_spec = step_specs.get(sr["step_id"])
                    output = sr.get("output") or {}
                    if step_spec and output:
                        state_key = TOOL_STATE_KEYS.get(step_spec.tool, step_spec.id)
                        initial_state[state_key] = output
                        if step_spec.id != state_key:
                            initial_state[step_spec.id] = output
                elif sr["status"] == StepStatus.SKIPPED.value and (
                    sr.get("output") or {}
                ).get("resumed_from_previous_run"):
                    completed_steps.add(sr["step_id"])
            self.repo.update_workflow_run(run_id, status=WorkflowRunStatus.RUNNING.value)
        else:
            if resume_from_run_id:
                prev_run = self.repo.get_workflow_run(resume_from_run_id)
                if prev_run:
                    initial_state = copy.deepcopy(prev_run.get("context") or {})
                    for sr in self.repo.list_step_runs(resume_from_run_id):
                        if sr["status"] == StepStatus.COMPLETED.value or (
                            sr["status"] == StepStatus.SKIPPED.value
                            and (sr.get("output") or {}).get("resumed_from_previous_run")
                        ):
                            completed_steps.add(sr["step_id"])

            run = self.repo.create_workflow_run(
                claim_id=claim["id"],
                workflow_id=workflow_row["id"],
                workflow_version=workflow_row["version"],
                trace_id=trace_id,
                context=initial_state,
            )
            run_id = run["id"]
        state = copy.deepcopy(initial_state)
        sim_map = dict(simulate_failures or {})
        sim_lock = threading.Lock()

        for wave_index, wave in enumerate(waves):
            pending_steps: list[WorkflowStepSpec] = []
            for step in wave:
                if step.id in completed_steps:
                    self.repo.record_step_run(
                        run_id=run_id,
                        step_id=step.id,
                        tool_name=step.tool,
                        attempt_count=0,
                        status=StepStatus.SKIPPED.value,
                        input_data={"resumed_from": resume_from_run_id},
                        output_data={"resumed_from_previous_run": True},
                        duration_ms=0,
                    )
                else:
                    pending_steps.append(step)

            if not pending_steps:
                continue

            self.repo.update_workflow_run(
                run_id,
                current_step_id=",".join(s.id for s in pending_steps),
            )

            wave_results: list[tuple[WorkflowStepSpec, str, dict[str, Any] | None, str | None]] = []
            if len(pending_steps) == 1:
                step = pending_steps[0]
                ctx = ToolContext(
                    claim=claim,
                    policy=policy,
                    documents=documents,
                    step_outputs=state,
                    settings=self.settings,
                    repo=self.repo,
                    storage=getattr(self, "storage", None),
                    trace_id=trace_id,
                    simulate_failures=sim_map,
                    current_step_id=step.id,
                    _sim_lock=sim_lock,
                )
                _, state_key, output, err = self._run_single_step(run_id=run_id, step=step, tool_ctx=ctx)
                wave_results.append((step, state_key, output, err))
            else:
                with ThreadPoolExecutor(max_workers=min(4, len(pending_steps))) as pool:
                    futures = {}
                    for step in pending_steps:
                        ctx = ToolContext(
                            claim=claim,
                            policy=policy,
                            documents=documents,
                            step_outputs=copy.deepcopy(state),
                            settings=self.settings,
                            repo=self.repo,
                            storage=getattr(self, "storage", None),
                            trace_id=trace_id,
                            simulate_failures=sim_map,
                            current_step_id=step.id,
                            _sim_lock=sim_lock,
                        )
                        fut = pool.submit(self._run_single_step, run_id=run_id, step=step, tool_ctx=ctx)
                        futures[fut] = step
                    for fut in as_completed(futures):
                        step = futures[fut]
                        _, state_key, output, err = fut.result()
                        wave_results.append((step, state_key, output, err))

            fatal_error: str | None = None
            for step, state_key, output, err in wave_results:
                if err is None:
                    if output is not None:
                        state[state_key] = output
                        if step.id != state_key:
                            state[step.id] = output
                else:
                    if step.on_failure == "FAIL_WORKFLOW":
                        fatal_error = f"Step '{step.id}' ({step.tool}) failed: {err}"
                    elif step.on_failure == "ROUTE_MANUAL_REVIEW":
                        state["forced_manual_review"] = True
                        state.setdefault("step_warnings", []).append(
                            f"Step '{step.id}' failed ({err}); routed to manual review."
                        )
                    else:
                        state.setdefault("step_warnings", []).append(
                            f"Non-critical step '{step.id}' failed ({err}); continuing."
                        )

            self.repo.update_workflow_run(run_id, context=state)
            self.repo.append_audit(
                claim_id=claim["id"],
                actor_id=None,
                actor_role="SYSTEM",
                event_type="WORKFLOW_WAVE_CHECKPOINTED",
                payload={
                    "run_id": run_id,
                    "wave_index": wave_index,
                    "completed_step_ids": [s.id for s, _, output, err in wave_results if err is None and output is not None],
                    "trace_id": trace_id,
                },
                trace_id=trace_id,
            )

            if fatal_error:
                self.metrics.inc("workflow_run.failed")
                final_run = self.repo.update_workflow_run(
                    run_id,
                    status=WorkflowRunStatus.FAILED.value,
                    context=state,
                    error_message=fatal_error,
                    completed=True,
                )
                final_run["steps"] = self.repo.list_step_runs(run_id)
                return final_run

        self.metrics.inc("workflow_run.completed")
        final_run = self.repo.update_workflow_run(
            run_id,
            status=WorkflowRunStatus.COMPLETED.value,
            context=state,
            completed=True,
        )
        final_run["steps"] = self.repo.list_step_runs(run_id)
        return final_run
