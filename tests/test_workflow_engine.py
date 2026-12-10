"""Tests for NL workflow compiler, DAG acyclicity validator, parallel waves, retries, and resume."""

from __future__ import annotations

from decimal import Decimal

import pytest

from claimpilot.api.http_app import ClaimPilotWSGIApp
from claimpilot.domain.enums import StepStatus, WorkflowRunStatus
from claimpilot.domain.exceptions import WorkflowValidationError
from claimpilot.domain.schemas import WorkflowSpec, WorkflowStepSpec
from claimpilot.workflows.compiler import (
    compile_natural_language_workflow,
    default_workflow_spec,
    validate_workflow_spec,
)


def test_default_workflow_has_parallel_verification_wave():
    spec = default_workflow_spec()
    waves = validate_workflow_spec(spec)
    wave_ids = [[s.id for s in wave] for wave in waves]
    assert wave_ids[0] == ["intake"]
    assert set(wave_ids[1]) == {"policy_check", "doc_extraction", "evidence"}
    assert wave_ids[2] == ["assessment"]


def test_dag_validator_rejects_cycles_and_unknown_tools():
    cyclic = WorkflowSpec(
        steps=[
            WorkflowStepSpec(id="a", name="A", tool="intake_extract", depends_on=["b"]),
            WorkflowStepSpec(id="b", name="B", tool="verify_policy", depends_on=["a"]),
        ]
    )
    with pytest.raises(WorkflowValidationError, match="cycle"):
        validate_workflow_spec(cyclic)

    unknown = WorkflowSpec(
        steps=[
            WorkflowStepSpec(id="a", name="A", tool="drop_database_tool", depends_on=[]),
        ]
    )
    with pytest.raises(WorkflowValidationError, match="Unknown tool"):
        validate_workflow_spec(unknown)


def test_nl_compiler_extracts_threshold_retries_and_sequential_mode():
    spec = compile_natural_language_workflow(
        "Run intake, then run verification steps sequential with 4 retries, "
        "route claims above 1.2 lakh to manual review, and only notify if eligible."
    )
    assert spec.manual_review_threshold_inr == Decimal("120000.00")
    assert all(s.retry_policy.max_attempts == 4 for s in spec.steps)
    waves = validate_workflow_spec(spec)
    assert all(len(w) == 1 for w in waves)
    notify_step = next(s for s in spec.steps if s.id == "notify")
    assert notify_step.condition is not None
    assert notify_step.condition.field == "policy_check.eligible"


def test_workflow_engine_transient_retry_and_resumable_recovery(app: ClaimPilotWSGIApp):
    policy = app.repo.get_policy("pol_comp_zerodep_01")
    wf = app.repo.get_active_workflow()
    assert policy is not None and wf is not None

    claim = app.repo.create_claim(
        {
            "policy_id": policy["id"],
            "customer_id": policy["user_id"],
            "language": "en",
            "status": "PROCESSING",
            "incident_date": "2026-08-10",
            "incident_location": "MG Road, Bengaluru",
            "incident_description": "Front bumper and headlamp damaged in minor traffic collision.",
            "damaged_zones": ["front_bumper", "headlamp"],
            "third_party_involved": False,
            "drivable": True,
            "workflow_id": wf["id"],
            "workflow_version": wf["version"],
        }
    )

    # 1) Transient failure (fails twice, succeeds on 3rd attempt)
    run_transient = app.engine.execute_run(
        claim=claim,
        policy=policy,
        documents=[],
        workflow_row=wf,
        trace_id="trc_retry_test",
        simulate_failures={"doc_extraction": 2},
    )
    assert run_transient["status"] == WorkflowRunStatus.COMPLETED.value
    doc_step = next(s for s in run_transient["steps"] if s["step_id"] == "doc_extraction")
    assert doc_step["attempt_count"] == 3
    assert doc_step["status"] == StepStatus.COMPLETED.value

    # 2) Persistent failure exhausting retries -> FAILED run -> resume skips completed steps
    run_failed = app.engine.execute_run(
        claim=claim,
        policy=policy,
        documents=[],
        workflow_row=wf,
        trace_id="trc_fail_test",
        simulate_failures={"assessment": 5},
    )
    assert run_failed["status"] == WorkflowRunStatus.FAILED.value
    failed_assessment = next(s for s in run_failed["steps"] if s["step_id"] == "assessment")
    assert failed_assessment["status"] == StepStatus.FAILED.value

    run_resumed = app.engine.execute_run(
        claim=claim,
        policy=policy,
        documents=[],
        workflow_row=wf,
        trace_id="trc_resume_test",
        simulate_failures={},
        resume_from_run_id=run_failed["id"],
    )
    assert run_resumed["status"] == WorkflowRunStatus.COMPLETED.value
    intake_step = next(s for s in run_resumed["steps"] if s["step_id"] == "intake")
    assert intake_step["attempt_count"] == 0
    assert intake_step["output"]["resumed_from_previous_run"] is True
