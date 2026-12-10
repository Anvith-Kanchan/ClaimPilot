from __future__ import annotations

from types import SimpleNamespace

import pytest

from claimpilot.domain.exceptions import WorkflowValidationError
from claimpilot.domain.schemas import WorkflowCondition, WorkflowStepSpec
from claimpilot.workflows.compiler import compile_natural_language_workflow, default_workflow_spec, validate_workflow_spec
from claimpilot.workflows.engine import evaluate_condition


def test_recursive_conditions_all_any_not_and_safe_operators():
    context = {
        "intake": {"incident_type": "theft", "detected_zones": ["windshield"]},
        "assessment": {"settlement": {"net_payable_estimate": "12500.00"}},
        "doc_extraction": {"missing_docs": ["FIR"]},
    }
    condition = WorkflowCondition.model_validate({
        "all": [
            {"any": [
                {"field": "intake.incident_type", "operator": "==", "value": "theft"},
                {"field": "intake.incident_type", "operator": "==", "value": "fire"},
            ]},
            {"not": {"field": "assessment.settlement.net_payable_estimate", "operator": ">", "value": "15000"}},
            {"field": "doc_extraction.missing_docs", "operator": "contains", "value": "FIR"},
        ]
    })
    assert evaluate_condition(condition, context)
    assert not evaluate_condition(WorkflowCondition(field="missing.path", operator="exists"), context)
    assert evaluate_condition(WorkflowCondition(field="missing.path", operator="not_exists"), context)
    assert evaluate_condition(WorkflowCondition(field="intake.incident_type", operator="regex", value="^theft$"), context)
    assert not evaluate_condition(WorkflowCondition(field="intake.incident_type", operator="regex", value="(a+)+$"), context)


def test_nl_compiler_creates_theft_else_merge_and_senior_assignment():
    spec = compile_natural_language_workflow(
        "If theft or fire, require FIR and flag fraud for SIU; else log a compliance note. "
        "If estimated settlement exceeds INR 75,000, assign a senior surveyor. "
        "Always run checker before notifying. Use 4 retries and parallel processing."
    )
    by_id = {step.id: step for step in spec.steps}
    assert by_id["siu_escalation"].tool == "flag_fraud_siu"
    assert by_id["non_siu_branch"].condition.not_condition is not None
    assert by_id["investigation_merge"].branch_mode == "ANY_DEP_SUCCEEDS"
    assert by_id["senior_surveyor"].tool == "assign_senior_surveyor"
    assert all(step.retry_policy.max_attempts == 4 for step in spec.steps)
    validate_workflow_spec(spec, enforce_safety=True)


def test_nl_compiler_builds_glass_fast_track_skip_evidence_path():
    spec = compile_natural_language_workflow(
        "If glass-only under INR 15,000, skip evidence deep scan and fast-track candidate to handler. "
        "Always run checker before notifying."
    )
    by_id = {step.id: step for step in spec.steps}
    assert by_id["evidence"].condition.not_condition is not None
    assert by_id["evidence"].depends_on == ["doc_extraction"]
    assert by_id["assessment"].branch_mode == "ANY_DEP_SUCCEEDS"
    assert by_id["glass_fast_track"].tool == "check_glass_fast_track"
    validate_workflow_spec(spec, enforce_safety=True)


def test_safety_gate_rejects_autonomous_decision_unknown_field_missing_checker_and_missing_policy():
    spec = default_workflow_spec()
    bad = spec.model_copy(deep=True)
    bad.steps[-1].params["status"] = "APPROVED"
    with pytest.raises(WorkflowValidationError, match="terminal decision"):
        validate_workflow_spec(bad, enforce_safety=True)

    bad = spec.model_copy(deep=True)
    bad.steps[-1].condition = WorkflowCondition(field="assessment.settelment.unknown", operator="exists")
    with pytest.raises(WorkflowValidationError, match="Unknown condition field"):
        validate_workflow_spec(bad, enforce_safety=True)

    bad = spec.model_copy(deep=True)
    bad.steps = [step for step in bad.steps if step.tool not in {"checker_verify", "notify_customer"}]
    with pytest.raises(WorkflowValidationError, match="checker_verify"):
        validate_workflow_spec(bad, enforce_safety=True)

    bad = default_workflow_spec()
    next(step for step in bad.steps if step.id == "policy_check").tool = "extract_documents"
    with pytest.raises(WorkflowValidationError, match="verify_policy"):
        validate_workflow_spec(bad, enforce_safety=True)


def test_engine_branch_join_and_simulation_is_side_effect_free(app):
    theft = WorkflowCondition(field="intake.incident_type", operator="==", value="theft")
    spec = default_workflow_spec()
    spec.steps.extend([
        WorkflowStepSpec(id="theft_path", name="Theft path", tool="flag_fraud_siu",
                         depends_on=["intake"], condition=theft),
        WorkflowStepSpec(id="non_theft_path", name="Non-theft path", tool="log_compliance_note",
                         depends_on=["intake"], condition=WorkflowCondition(not_condition=theft)),
        WorkflowStepSpec(id="branch_join", name="Merge", tool="log_compliance_note",
                         depends_on=["theft_path", "non_theft_path"], branch_mode="ANY_DEP_SUCCEEDS"),
    ])
    validate_workflow_spec(spec, enforce_safety=True)
    result = app.engine.simulate_spec(spec, {"intake": {"incident_type": "collision"}})
    statuses = {item["step_id"]: item["status"] for item in result["steps"]}
    assert statuses["theft_path"] == "WOULD_SKIP"
    assert statuses["non_theft_path"] == "WOULD_RUN"
    assert statuses["branch_join"] == "WOULD_RUN"


def test_tools_persist_siu_assignment_and_compliance_records(app):
    from claimpilot.agents.tools import ToolContext, assign_senior_surveyor, flag_fraud_siu, log_compliance_note

    policy = app.repo.get_policy("pol_comp_zerodep_01")
    claim = app.repo.create_claim({
        "policy_id": policy["id"], "customer_id": policy["user_id"], "language": "en",
        "status": "PROCESSING", "incident_date": "2026-12-10",
        "incident_location": "Bengaluru", "incident_description": "Front bumper damaged in collision.",
        "damaged_zones": ["front_bumper"], "workflow_id": app.repo.get_active_workflow()["id"],
        "workflow_version": 1,
    })
    ctx = ToolContext(claim=claim, policy=policy, documents=[], repo=app.repo,
                      settings=app.settings, trace_id="trace-workflow-tools")
    siu = flag_fraud_siu(ctx, {"reason": "Duplicate evidence"})
    assignment = assign_senior_surveyor(ctx, {"reason": "High value"})
    note = log_compliance_note(ctx, {"reference": "OPS-01", "category": "PROCESS", "note": "Reviewed"})
    assert siu["priority"] == "URGENT"
    assert app.repo.db.fetchone("SELECT id FROM claim_escalations WHERE id = ?", (siu["escalation_id"],))
    assert app.repo.db.fetchone("SELECT id FROM claim_assignments WHERE id = ?", (assignment["assignment_id"],))
    assert app.repo.db.fetchone("SELECT id FROM claim_compliance_notes WHERE id = ?", (note["note_id"],))
    assert app.repo.get_claim(claim["id"])["priority"] == "URGENT"


def test_admin_workflow_apis_rbac_validate_generate_save_and_simulate(client, admin_headers, customer_headers):
    spec = default_workflow_spec().model_dump(mode="json", by_alias=True)
    assert client.get("/api/v1/workflows/tools", headers=customer_headers).status_code == 403

    catalog = client.get("/api/v1/workflows/tools", headers=admin_headers)
    assert catalog.status_code == 200
    names = {item["name"] for item in catalog.get_json()["tools"]}
    assert {"flag_fraud_siu", "assign_senior_surveyor", "check_glass_fast_track"} <= names

    validation = client.post("/api/v1/workflows/validate", headers=admin_headers, json={"spec": spec})
    assert validation.status_code == 200 and validation.get_json()["valid"] is True

    generated = client.post(
        "/api/v1/workflows/generate", headers=admin_headers,
        json={"description_nl": "If theft or fire flag fraud for SIU, else log a compliance note. Always run checker before notifying."},
    )
    assert generated.status_code == 200, generated.get_data(as_text=True)

    saved = client.post("/api/v1/workflows/save", headers=admin_headers, json={
        "name": "visual_editor_test", "description_nl": "Saved from workflow editor",
        "spec": generated.get_json()["spec"], "activate": False,
    })
    assert saved.status_code == 201, saved.get_data(as_text=True)
    saved_spec = saved.get_json()["workflow"]["spec"]
    assert saved_spec["steps"][-1]["tool"] == "log_compliance_note"

    simulation = client.post("/api/v1/workflows/simulate", headers=admin_headers, json={
        "spec": saved_spec,
        "sample_context": {"intake": {"incident_type": "collision", "detected_zones": ["front_bumper"]}},
    })
    assert simulation.status_code == 200
    assert all(row["status"] in {"WOULD_RUN", "WOULD_SKIP"} for row in simulation.get_json()["steps"])


def test_simulation_accepts_compact_claim_facing_attributes(app):
    spec = compile_natural_language_workflow(
        "When estimated settlement > INR 75000 then assign a senior surveyor."
    )
    result = app.engine.simulate_spec(spec, {
        "incident_type": "collision",
        "estimated_amount": "120000",
        "eligible": True,
        "duplicate_photo": False,
    })
    by_id = {step["step_id"]: step["status"] for step in result["steps"]}
    senior = next(step for step in spec.steps if step.tool == "assign_senior_surveyor")
    assert by_id[senior.id] == "WOULD_RUN"


def test_explicit_if_then_else_parser_composes_general_policy_branches():
    spec = compile_natural_language_workflow(
        "When policy is eligible then flag fraud for SIU else log a compliance note. "
        "Always run checker before notifying."
    )
    yes = next(step for step in spec.steps if step.id.startswith("policy_1_then_flag_fraud_siu"))
    no = next(step for step in spec.steps if step.id.startswith("policy_1_else_log_compliance_note"))
    merge = next(step for step in spec.steps if step.id == "policy_1_merge")
    assert yes.condition.field == "policy_check.eligible"
    assert no.condition.not_condition.field == "policy_check.eligible"
    assert merge.branch_mode == "ANY_DEP_SUCCEEDS"
    checker = next(step for step in spec.steps if step.tool == "checker_verify")
    assert merge.id in checker.depends_on


def test_llm_synthesis_uses_machine_readable_catalog_and_schema(monkeypatch):
    from claimpilot.workflows.compiler import default_workflow_spec

    expected = default_workflow_spec().model_dump(mode="json", by_alias=True)
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"spec": expected}

    def fake_post(url, *, timeout, headers, json):
        captured.update({"url": url, "timeout": timeout, "headers": headers, "payload": json})
        return FakeResponse()

    monkeypatch.setattr("httpx.post", fake_post)
    settings = SimpleNamespace(
        workflow_llm_api_url="https://workflow.example.test/generate",
        ai_api_key="test-key",
    )
    result = compile_natural_language_workflow(
        "Create a governed claim workflow and notify after checker verification.",
        settings=settings,
    )
    assert result.model_dump(mode="json", by_alias=True) == expected
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["payload"]["tool_catalog"]
    assert "steps" in captured["payload"]["workflow_spec_schema"]["properties"]


def test_real_engine_executes_only_one_if_else_branch_and_merges(app):
    from claimpilot.domain.enums import StepStatus, WorkflowRunStatus
    from claimpilot.domain.schemas import WorkflowCondition, WorkflowStepSpec

    policy = app.repo.get_policy("pol_comp_zerodep_01")
    workflow = app.repo.get_active_workflow()
    assert policy is not None and workflow is not None
    claim = app.repo.create_claim({
        "policy_id": policy["id"],
        "customer_id": policy["user_id"],
        "language": "en",
        "status": "PROCESSING",
        "incident_date": "2026-08-10",
        "incident_location": "MG Road, Bengaluru",
        "incident_description": "Minor collision damaged the front bumper and headlamp.",
        "damaged_zones": ["front_bumper", "headlamp"],
        "third_party_involved": False,
        "drivable": True,
        "workflow_id": workflow["id"],
        "workflow_version": workflow["version"],
    })
    spec = default_workflow_spec()
    english = WorkflowCondition(field="intake.language", operator="==", value="en")
    spec.steps.extend([
        WorkflowStepSpec(
            id="if_english", name="English compliance path", tool="log_compliance_note",
            depends_on=["intake"], condition=english,
            params={"category": "LANGUAGE_PATH", "note": "English branch selected."},
        ),
        WorkflowStepSpec(
            id="else_other_language", name="Other language path", tool="flag_fraud_siu",
            depends_on=["intake"], condition=WorkflowCondition(not_condition=english),
            params={"reason": "Alternate language branch test."},
            on_failure="ROUTE_MANUAL_REVIEW",
        ),
        WorkflowStepSpec(
            id="conditional_join", name="Conditional branch join", tool="log_compliance_note",
            depends_on=["if_english", "else_other_language"], branch_mode="ANY_DEP_SUCCEEDS",
            params={"category": "BRANCH_JOIN", "note": "One successful branch is sufficient."},
        ),
    ])
    checker = next(step for step in spec.steps if step.tool == "checker_verify")
    checker.depends_on.append("conditional_join")
    run = app.engine.execute_run(
        claim=claim,
        policy=policy,
        documents=[],
        workflow_row={**workflow, "spec": spec.model_dump(mode="json", by_alias=True)},
        trace_id="trc-real-branch-engine",
    )
    assert run["status"] == WorkflowRunStatus.COMPLETED.value
    rows = {row["step_id"]: row for row in run["steps"]}
    assert rows["if_english"]["status"] == StepStatus.COMPLETED.value
    assert rows["else_other_language"]["status"] == StepStatus.SKIPPED.value
    assert rows["conditional_join"]["status"] == StepStatus.COMPLETED.value
    assert app.repo.get_claim(claim["id"])["status"] not in {"APPROVED", "REJECTED"}
