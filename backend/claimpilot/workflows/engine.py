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
    """Evaluate recursive conditions without eval or unbounded regex processing."""
    if condition is None:
        return True
    if condition.all is not None:
        return all(evaluate_condition(child, context) for child in condition.all)
    if condition.any is not None:
        return any(evaluate_condition(child, context) for child in condition.any)
    if condition.not_condition is not None:
        return not evaluate_condition(condition.not_condition, context)

    assert condition.field is not None and condition.operator is not None
    actual = _resolve_field(context, condition.field)
    expected = condition.value
    op = condition.operator
    if op == "exists":
        return actual is not None
    if op == "not_exists":
        return actual is None
    if op == "contains":
        return expected in actual if isinstance(actual, (list, tuple, set, str, dict)) else False
    if op == "regex":
        import re
        if not isinstance(actual, str) or not isinstance(expected, str) or len(actual) > 4096 or len(expected) > 128:
            return False
        if re.search(r"\([^)]*[+*][^)]*\)[+*{]", expected) or re.search(r"(?:\.\*|\.\+).*(?:\.\*|\.\+)", expected):
            return False
        try:
            return re.search(expected, actual) is not None
        except re.error:
            return False
    if op in {"==", "!="}:
        left, right = _to_decimal_if_numeric(actual), _to_decimal_if_numeric(expected)
        if left is not None and right is not None:
            return left == right if op == "==" else left != right
        return actual == expected if op == "==" else actual != expected
    if op in {"in", "not_in"}:
        values = expected if isinstance(expected, (list, tuple, set, str)) else [expected]
        result = actual in values
        return result if op == "in" else not result
    left, right = _to_decimal_if_numeric(actual), _to_decimal_if_numeric(expected)
    if left is None or right is None:
        return False
    if op == ">":
        return left > right
    if op == ">=":
        return left >= right
    if op == "<":
        return left < right
    if op == "<=":
        return left <= right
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
        self.storage: Any | None = None
        self.storage: Any | None = None

    def simulate_spec(self, spec: WorkflowSpec, sample_context: dict[str, Any]) -> dict[str, Any]:
        """Pure branch simulation that does not touch storage, DB or agent tools."""
        waves = validate_workflow_spec(spec, enforce_safety=True)
        # Accept canonical tool-output contexts and compact claim-facing attributes.
        context = copy.deepcopy(sample_context)
        aliases = {
            "incident_type": ("intake", "incident_type"),
            "detected_zones": ("intake", "detected_zones"),
            "eligible": ("policy_check", "eligible"),
            "duplicate_photo": ("evidence", "near_duplicate_photo_detected"),
            "missing_docs": ("doc_extraction", "missing_docs"),
        }
        for source, (namespace, field_name) in aliases.items():
            if source not in context:
                continue
            bucket = context.setdefault(namespace, {})
            if isinstance(bucket, dict):
                bucket.setdefault(field_name, context[source])
        estimated_amount = next(
            (context[key] for key in ("estimated_amount_inr", "estimated_amount", "net_payable_estimate") if key in context),
            None,
        )
        if estimated_amount is not None:
            assessment = context.setdefault("assessment", {})
            if isinstance(assessment, dict):
                settlement = assessment.setdefault("settlement", {})
                if isinstance(settlement, dict):
                    settlement.setdefault("net_payable_estimate", estimated_amount)
        statuses: dict[str, str] = {}
        trace: list[dict[str, Any]] = []
        for wave_index, wave in enumerate(waves):
            for step in wave:
                deps = [statuses.get(dep) for dep in step.depends_on]
                if not step.depends_on:
                    deps_ready = True
                elif step.branch_mode == "ANY_DEP_SUCCEEDS":
                    deps_ready = any(value == "COMPLETED" for value in deps)
                else:
                    deps_ready = all(value == "COMPLETED" for value in deps)
                condition_ready = evaluate_condition(step.condition, context)
                run = deps_ready and condition_ready
                statuses[step.id] = "COMPLETED" if run else "SKIPPED"
                trace.append({
                    "step_id": step.id, "tool": step.tool, "wave": wave_index,
                    "status": "WOULD_RUN" if run else "WOULD_SKIP",
                    "reason": None if run else ("condition_false" if deps_ready else "branch_dependencies_not_satisfied"),
                })
        return {
            "steps": trace,
            "waves": [[step.id for step in wave] for wave in waves],
            "executed_step_ids": [item["step_id"] for item in trace if item["status"] == "WOULD_RUN"],
            "skipped_step_ids": [item["step_id"] for item in trace if item["status"] == "WOULD_SKIP"],
        }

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
        waves = validate_workflow_spec(spec, enforce_safety=True)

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
            persisted = self.repo.list_step_runs(run_id)
            step_states: dict[str, str] = {}
            for row in persisted:
                row_output = row.get("output") or {}
                step_states[row["step_id"]] = (
                    StepStatus.COMPLETED.value
                    if row["status"] == StepStatus.SKIPPED.value and row_output.get("resumed_from_previous_run")
                    else row["status"]
                )

            pending_steps: list[WorkflowStepSpec] = []
            for step in wave:
                if step.id in completed_steps:
                    self.repo.record_step_run(
                        run_id=run_id, step_id=step.id, tool_name=step.tool,
                        attempt_count=0, status=StepStatus.SKIPPED.value,
                        input_data={"resumed_from": resume_from_run_id},
                        output_data={"resumed_from_previous_run": True}, duration_ms=0,
                    )
                    step_states[step.id] = StepStatus.COMPLETED.value
                    continue
                dependencies = [step_states.get(dep) for dep in step.depends_on]
                dependencies_ready = True
                if step.depends_on and step.branch_mode == "ALL_DEPS_SUCCEED":
                    dependencies_ready = all(value == StepStatus.COMPLETED.value for value in dependencies)
                elif step.depends_on and step.branch_mode == "ANY_DEP_SUCCEEDS":
                    has_success = any(value == StepStatus.COMPLETED.value for value in dependencies)
                    fatal_failure = any(
                        value == StepStatus.FAILED.value
                        and next((candidate.on_failure for candidate in spec.steps if candidate.id == dep), "FAIL_WORKFLOW") == "FAIL_WORKFLOW"
                        for dep, value in zip(step.depends_on, dependencies)
                    )
                    dependencies_ready = has_success and not fatal_failure
                if not dependencies_ready:
                    self.repo.record_step_run(
                        run_id=run_id, step_id=step.id, tool_name=step.tool,
                        attempt_count=0, status=StepStatus.SKIPPED.value,
                        input_data={"depends_on": step.depends_on, "dependency_states": dependencies},
                        output_data={"skipped_reason": "branch_dependencies_not_satisfied"},
                        duration_ms=0,
                    )
                    step_states[step.id] = StepStatus.SKIPPED.value
                    continue
                pending_steps.append(step)

            if not pending_steps:
                self.repo.update_workflow_run(run_id, context=state)
                self.repo.append_audit(
                    claim_id=claim["id"], actor_id=None, actor_role="SYSTEM",
                    event_type="WORKFLOW_WAVE_CHECKPOINTED",
                    payload={"run_id": run_id, "wave_index": wave_index,
                             "completed_step_ids": [], "skipped_step_ids": [step.id for step in wave],
                             "trace_id": trace_id},
                    trace_id=trace_id,
                )
                continue

            self.repo.update_workflow_run(run_id, current_step_id=",".join(step.id for step in pending_steps))
            wave_results: list[tuple[WorkflowStepSpec, str, dict[str, Any] | None, str | None]] = []
            if len(pending_steps) == 1:
                step = pending_steps[0]
                context = ToolContext(
                    claim=claim, policy=policy, documents=documents, step_outputs=state,
                    settings=self.settings, repo=self.repo, storage=getattr(self, "storage", None),
                    trace_id=trace_id, simulate_failures=sim_map, current_step_id=step.id, _sim_lock=sim_lock,
                )
                _, state_key, output, error = self._run_single_step(run_id=run_id, step=step, tool_ctx=context)
                wave_results.append((step, state_key, output, error))
            else:
                with ThreadPoolExecutor(max_workers=min(4, len(pending_steps))) as pool:
                    futures = {}
                    for step in pending_steps:
                        context = ToolContext(
                            claim=claim, policy=policy, documents=documents, step_outputs=copy.deepcopy(state),
                            settings=self.settings, repo=self.repo, storage=getattr(self, "storage", None),
                            trace_id=trace_id, simulate_failures=sim_map, current_step_id=step.id, _sim_lock=sim_lock,
                        )
                        futures[pool.submit(self._run_single_step, run_id=run_id, step=step, tool_ctx=context)] = step
                    for future in as_completed(futures):
                        step = futures[future]
                        _, state_key, output, error = future.result()
                        wave_results.append((step, state_key, output, error))

            fatal_error: str | None = None
            for step, state_key, output, error in wave_results:
                if error is None:
                    if output is not None:
                        state[state_key] = output
                        if step.id != state_key:
                            state[step.id] = output
                elif step.on_failure == "FAIL_WORKFLOW":
                    fatal_error = f"Step '{step.id}' ({step.tool}) failed: {error}"
                elif step.on_failure == "ROUTE_MANUAL_REVIEW":
                    state["forced_manual_review"] = True
                    state.setdefault("step_warnings", []).append(
                        f"Step '{step.id}' failed ({error}); routed to manual review."
                    )
                else:
                    state.setdefault("step_warnings", []).append(
                        f"Non-critical step '{step.id}' failed ({error}); continuing."
                    )

            self.repo.update_workflow_run(run_id, context=state)
            rows_after = self.repo.list_step_runs(run_id)
            statuses_after = {row["step_id"]: row["status"] for row in rows_after}
            self.repo.append_audit(
                claim_id=claim["id"], actor_id=None, actor_role="SYSTEM",
                event_type="WORKFLOW_WAVE_CHECKPOINTED",
                payload={
                    "run_id": run_id, "wave_index": wave_index,
                    "completed_step_ids": [
                        step.id for step, _, output, error in wave_results if error is None and output is not None
                    ],
                    "skipped_step_ids": [
                        step.id for step in wave if statuses_after.get(step.id) == StepStatus.SKIPPED.value
                    ],
                    "trace_id": trace_id,
                },
                trace_id=trace_id,
            )
            if fatal_error:
                self.metrics.inc("workflow_run.failed")
                failed = self.repo.update_workflow_run(
                    run_id, status=WorkflowRunStatus.FAILED.value,
                    context=state, error_message=fatal_error, completed=True,
                )
                failed["steps"] = self.repo.list_step_runs(run_id)
                return failed

        self.metrics.inc("workflow_run.completed")
        final_run = self.repo.update_workflow_run(
            run_id,
            status=WorkflowRunStatus.COMPLETED.value,
            context=state,
            completed=True,
        )
        final_run["steps"] = self.repo.list_step_runs(run_id)
        return final_run
