"""Natural-language workflow compiler and strict DAG validator."""

from __future__ import annotations

import re
from collections import deque
from decimal import Decimal

from claimpilot.agents.tools import TOOL_REGISTRY
from claimpilot.domain.exceptions import WorkflowValidationError
from claimpilot.domain.schemas import (
    RetryPolicy,
    WorkflowCondition,
    WorkflowSpec,
    WorkflowStepSpec,
)
from claimpilot.security.sanitizer import reject_if_malicious_workflow_prompt


def default_workflow_spec(manual_review_threshold_inr: Decimal = Decimal("50000")) -> WorkflowSpec:
    """Default production Indian motor accident claim DAG with parallel verification wave."""
    return WorkflowSpec(
        trigger="motor_accident_claim_submitted",
        manual_review_threshold_inr=manual_review_threshold_inr,
        steps=[
            WorkflowStepSpec(
                id="intake",
                name="Bilingual FNOL Intake Extraction",
                tool="intake_extract",
                depends_on=[],
                retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0),
                on_failure="FAIL_WORKFLOW",
            ),
            WorkflowStepSpec(
                id="policy_check",
                name="Deterministic Policy & Coverage Check",
                tool="verify_policy",
                depends_on=["intake"],
                parallel_group="verification_wave",
                retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0),
                on_failure="FAIL_WORKFLOW",
            ),
            WorkflowStepSpec(
                id="doc_extraction",
                name="Document OCR & Required Docs Check",
                tool="extract_documents",
                depends_on=["intake"],
                parallel_group="verification_wave",
                retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0),
                on_failure="FAIL_WORKFLOW",
            ),
            WorkflowStepSpec(
                id="evidence",
                name="Damage Photo & Duplicate Hash Analysis",
                tool="analyze_evidence",
                depends_on=["intake"],
                parallel_group="verification_wave",
                retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0),
                on_failure="ROUTE_MANUAL_REVIEW",
            ),
            WorkflowStepSpec(
                id="assessment",
                name="IRDAI Deterministic Settlement Calculator",
                tool="assess_damage",
                depends_on=["policy_check", "doc_extraction", "evidence"],
                retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0),
                on_failure="FAIL_WORKFLOW",
            ),
            WorkflowStepSpec(
                id="routing",
                name="Risk & Threshold Claim Routing",
                tool="route_claim",
                depends_on=["assessment"],
                params={"manual_review_threshold_inr": str(manual_review_threshold_inr)},
                retry_policy=RetryPolicy(max_attempts=2, backoff_multiplier=2.0),
                on_failure="ROUTE_MANUAL_REVIEW",
            ),
            WorkflowStepSpec(
                id="checker",
                name="Independent Maker-Checker Audit",
                tool="checker_verify",
                depends_on=["assessment", "routing"],
                params={"manual_review_threshold_inr": str(manual_review_threshold_inr)},
                retry_policy=RetryPolicy(max_attempts=2, backoff_multiplier=2.0),
                on_failure="FAIL_WORKFLOW",
            ),
            WorkflowStepSpec(
                id="notify",
                name="Localized Customer Status Notification",
                tool="notify_customer",
                depends_on=["checker"],
                retry_policy=RetryPolicy(max_attempts=2, backoff_multiplier=1.5),
                on_failure="CONTINUE",
            ),
        ],
    )


def validate_workflow_spec(
    spec: WorkflowSpec,
    allowed_tools: set[str] | None = None,
) -> list[list[WorkflowStepSpec]]:
    """Validate DAG structure (unique IDs, allowed tools, valid deps, acyclic) and return execution waves."""
    valid_tools = allowed_tools if allowed_tools is not None else set(TOOL_REGISTRY.keys())
    step_map: dict[str, WorkflowStepSpec] = {}
    for step in spec.steps:
        if step.id in step_map:
            raise WorkflowValidationError(f"Duplicate workflow step id '{step.id}'.")
        if step.tool not in valid_tools:
            raise WorkflowValidationError(
                f"Unknown tool '{step.tool}' in step '{step.id}'.",
                details={"allowed_tools": sorted(valid_tools)},
            )
        step_map[step.id] = step

    indegree: dict[str, int] = {sid: 0 for sid in step_map}
    dependents: dict[str, list[str]] = {sid: [] for sid in step_map}

    for step in spec.steps:
        for dep in step.depends_on:
            if dep == step.id:
                raise WorkflowValidationError(f"Workflow step '{step.id}' cannot depend on itself.")
            if dep not in step_map:
                raise WorkflowValidationError(
                    f"Workflow step '{step.id}' references unknown dependency '{dep}'."
                )
            indegree[step.id] += 1
            dependents[dep].append(step.id)

    waves: list[list[WorkflowStepSpec]] = []
    ready = deque(sorted(sid for sid, deg in indegree.items() if deg == 0))
    visited = 0

    while ready:
        wave_ids = list(ready)
        ready.clear()
        waves.append([step_map[sid] for sid in wave_ids])
        visited += len(wave_ids)
        next_ready: list[str] = []
        for sid in wave_ids:
            for child in dependents[sid]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    next_ready.append(child)
        for nid in sorted(next_ready):
            ready.append(nid)

    if visited != len(step_map):
        raise WorkflowValidationError("Workflow DAG contains a dependency cycle.")

    return waves


def _extract_threshold_inr(text: str, default: Decimal) -> Decimal:
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|lacs)\b", text, re.I)
    if lakh_match:
        return (Decimal(lakh_match.group(1)) * Decimal("100000")).quantize(Decimal("0.01"))
    inr_match = re.search(r"(?:inr|rs\.?|₹|above|over|exceeds?)\s*([0-9][0-9,]{2,})", text, re.I)
    if inr_match:
        cleaned = inr_match.group(1).replace(",", "")
        try:
            return Decimal(cleaned)
        except Exception:
            pass
    return default


def compile_natural_language_workflow(
    description_nl: str,
    *,
    default_threshold: Decimal = Decimal("50000"),
) -> WorkflowSpec:
    """Compile an admin's natural-language policy description into a validated DAG WorkflowSpec."""
    cleaned = reject_if_malicious_workflow_prompt(description_nl)
    lowered = cleaned.lower()

    threshold = _extract_threshold_inr(cleaned, default_threshold)
    retry_attempts = 3
    retry_match = re.search(r"(\d)\s*(?:retries|retry|attempts)", lowered)
    if retry_match:
        retry_attempts = max(1, min(5, int(retry_match.group(1))))

    sequential_mode = "sequential" in lowered and "parallel" not in lowered
    skip_notify_if_ineligible = "only notify if eligible" in lowered or "notify eligible" in lowered
    fallback_manual = "fallback to manual" in lowered or "route to manual review on failure" in lowered

    spec = default_workflow_spec(manual_review_threshold_inr=threshold)
    for step in spec.steps:
        step.retry_policy = RetryPolicy(max_attempts=retry_attempts, backoff_multiplier=2.0)
        if fallback_manual and step.id in ("doc_extraction", "evidence", "assessment"):
            step.on_failure = "ROUTE_MANUAL_REVIEW"

    if sequential_mode:
        by_id = {s.id: s for s in spec.steps}
        by_id["policy_check"].parallel_group = None
        by_id["doc_extraction"].parallel_group = None
        by_id["doc_extraction"].depends_on = ["policy_check"]
        by_id["evidence"].parallel_group = None
        by_id["evidence"].depends_on = ["doc_extraction"]

    if skip_notify_if_ineligible:
        for step in spec.steps:
            if step.id == "notify":
                step.condition = WorkflowCondition(
                    field="policy_check.eligible",
                    operator="==",
                    value=True,
                )

    validate_workflow_spec(spec)
    return spec
