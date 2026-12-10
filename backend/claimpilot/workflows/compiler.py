"""Safety-bounded NL workflow compiler and DAG validator."""
from __future__ import annotations

import logging
import re
from collections import deque
from decimal import Decimal
from typing import Any

from claimpilot.agents.tools import TOOL_REGISTRY, TOOL_STATE_KEYS, WORKFLOW_TOOL_CATALOG
from claimpilot.domain.exceptions import WorkflowValidationError
from claimpilot.domain.schemas import RetryPolicy, WorkflowCondition, WorkflowSpec, WorkflowStepSpec
from claimpilot.security.sanitizer import reject_if_malicious_workflow_prompt


logger = logging.getLogger(__name__)

KNOWN_CONDITION_FIELDS = {
    "intake.incident_type", "intake.detected_zones", "intake.language",
    "intake.third_party_involved", "intake.police_report_needed", "intake.drivable",
    "policy_check.eligible", "policy_check.reason", "policy_check.coverage_type",
    "doc_extraction.missing_docs", "doc_extraction.repair_estimate_amount",
    "doc_extraction.policy_mismatches", "doc_extraction.expired_dl_documents",
    "doc_extraction.documents_extracted",
    "evidence.near_duplicate_photo_detected", "evidence.vision_detected_zones",
    "evidence.low_quality_document_ids", "evidence.duplicate_hash_detected",
    "assessment.settlement.net_payable_estimate", "assessment.confidence", "assessment.source",
    "routing.next_status", "routing.reasons", "checker.verdict", "notify.delivered",
    "missing_doc_nudge.requested_documents", "siu_escalation.queue", "siu_escalation.priority",
    "senior_surveyor.status", "glass_fast_track.eligible_candidate", "compliance_note.recorded",
}


def default_workflow_spec(manual_review_threshold_inr: Decimal = Decimal("50000")) -> WorkflowSpec:
    return WorkflowSpec(
        trigger="motor_accident_claim_submitted",
        manual_review_threshold_inr=manual_review_threshold_inr,
        steps=[
            WorkflowStepSpec(id="intake", name="Bilingual FNOL Intake Extraction", tool="intake_extract"),
            WorkflowStepSpec(id="policy_check", name="Deterministic Policy & Coverage Check", tool="verify_policy",
                             depends_on=["intake"], parallel_group="verification_wave",
                             retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0)),
            WorkflowStepSpec(id="doc_extraction", name="Document OCR & Required Docs Check", tool="extract_documents",
                             depends_on=["intake"], parallel_group="verification_wave",
                             retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0)),
            WorkflowStepSpec(id="evidence", name="Damage Photo & Duplicate Hash Analysis", tool="analyze_evidence",
                             depends_on=["intake"], parallel_group="verification_wave",
                             retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0),
                             on_failure="ROUTE_MANUAL_REVIEW"),
            WorkflowStepSpec(id="assessment", name="Deterministic IRDAI Settlement Calculator", tool="assess_damage",
                             depends_on=["policy_check", "doc_extraction", "evidence"],
                             retry_policy=RetryPolicy(max_attempts=3, backoff_multiplier=2.0)),
            WorkflowStepSpec(id="routing", name="Risk & Threshold Claim Routing", tool="route_claim",
                             depends_on=["assessment"],
                             params={"manual_review_threshold_inr": str(manual_review_threshold_inr)},
                             retry_policy=RetryPolicy(max_attempts=2, backoff_multiplier=2.0),
                             on_failure="ROUTE_MANUAL_REVIEW"),
            WorkflowStepSpec(id="checker", name="Independent Maker-Checker Audit", tool="checker_verify",
                             depends_on=["assessment", "routing"],
                             params={"manual_review_threshold_inr": str(manual_review_threshold_inr)},
                             retry_policy=RetryPolicy(max_attempts=2, backoff_multiplier=2.0)),
            WorkflowStepSpec(id="notify", name="Localized Customer Status Notification", tool="notify_customer",
                             depends_on=["checker"], retry_policy=RetryPolicy(max_attempts=2, backoff_multiplier=1.5),
                             on_failure="CONTINUE"),
        ],
    )


def _condition_fields(condition: WorkflowCondition | None):
    if condition is None:
        return
    if condition.all is not None:
        for child in condition.all:
            yield from _condition_fields(child)
    elif condition.any is not None:
        for child in condition.any:
            yield from _condition_fields(child)
    elif condition.not_condition is not None:
        yield from _condition_fields(condition.not_condition)
    elif condition.field:
        yield condition.field


def _contains_terminal_decision(value: Any, key: str = "") -> bool:
    if isinstance(value, dict):
        return any(_contains_terminal_decision(v, str(k)) for k, v in value.items())
    if isinstance(value, list):
        return any(_contains_terminal_decision(v, key) for v in value)
    return (
        isinstance(value, str)
        and key.lower() in {"status", "next_status", "decision", "claim_status", "target_status"}
        and value.strip().upper() in {"APPROVED", "REJECTED"}
    )


def _condition_complexity(condition: WorkflowCondition | None, depth: int = 1) -> int:
    if condition is None:
        return 0
    if depth > 8:
        raise WorkflowValidationError("Condition nesting cannot exceed 8 levels.")
    if condition.all is not None:
        return 1 + sum(_condition_complexity(child, depth + 1) for child in condition.all)
    if condition.any is not None:
        return 1 + sum(_condition_complexity(child, depth + 1) for child in condition.any)
    if condition.not_condition is not None:
        return 1 + _condition_complexity(condition.not_condition, depth + 1)
    if condition.operator == "regex":
        if not isinstance(condition.value, str) or len(condition.value) > 128:
            raise WorkflowValidationError("Regex conditions require a string pattern of at most 128 characters.")
        if re.search(r"\([^)]*[+*][^)]*\)[+*{]", condition.value) or re.search(r"(?:\.\*|\.\+).*(?:\.\*|\.\+)", condition.value):
            raise WorkflowValidationError("Regex condition contains a potentially catastrophic backtracking pattern.")
        try:
            re.compile(condition.value)
        except re.error as exc:
            raise WorkflowValidationError(f"Invalid regex condition: {exc}") from exc
    return 1


def enforce_workflow_safety_invariants(spec: WorkflowSpec) -> list[dict[str, Any]]:
    by_id = {step.id: step for step in spec.steps}
    by_tool: dict[str, list[WorkflowStepSpec]] = {}
    dependents: dict[str, list[str]] = {step.id: [] for step in spec.steps}
    for step in spec.steps:
        by_tool.setdefault(step.tool, []).append(step)
        if _contains_terminal_decision(step.params):
            raise WorkflowValidationError(
                f"Step '{step.id}' attempts a forbidden autonomous APPROVED/REJECTED terminal decision.",
                details={"step_id": step.id, "tool": step.tool},
            )
        if not 1 <= step.retry_policy.max_attempts <= 5:
            raise WorkflowValidationError(f"Retry count for step '{step.id}' must be between 1 and 5.")
        for dependency in step.depends_on:
            if dependency in dependents:
                dependents[dependency].append(step.id)

    def is_ancestor(ancestor: str, target: str) -> bool:
        pending = list(by_id[target].depends_on)
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            if current == ancestor:
                return True
            if current in by_id:
                pending.extend(by_id[current].depends_on)
        return False

    for assessment in by_tool.get("assess_damage", []):
        policies = by_tool.get("verify_policy", [])
        if not any(is_ancestor(policy.id, assessment.id) for policy in policies):
            raise WorkflowValidationError(
                f"assess_damage step '{assessment.id}' must have verify_policy as an ancestor.",
                details={"step_id": assessment.id, "required_ancestor_tool": "verify_policy"},
            )

    checkers = by_tool.get("checker_verify", [])
    if not checkers:
        raise WorkflowValidationError("checker_verify must be present in every workflow.")
    notifications = by_tool.get("notify_customer", [])
    for notify in notifications:
        if not any(is_ancestor(checker.id, notify.id) for checker in checkers):
            raise WorkflowValidationError(
                f"checker_verify must be an ancestor of notify_customer step '{notify.id}'.",
                details={"step_id": notify.id, "required_ancestor_tool": "checker_verify"},
            )
    if not notifications:
        for checker in checkers:
            if dependents.get(checker.id):
                raise WorkflowValidationError(
                    "Without notify_customer, checker_verify must be a terminal verification node.",
                    details={"step_id": checker.id, "dependents": dependents[checker.id]},
                )

    for step in spec.steps:
        for field_path in _condition_fields(step.condition):
            if field_path not in KNOWN_CONDITION_FIELDS:
                raise WorkflowValidationError(
                    f"Unknown condition field '{field_path}' in step '{step.id}'.",
                    details={"step_id": step.id, "known_fields": sorted(KNOWN_CONDITION_FIELDS)},
                )
            root = field_path.split(".", 1)[0]
            producers = [
                candidate.id for candidate in spec.steps
                if candidate.id == root or TOOL_STATE_KEYS.get(candidate.tool) == root
            ]
            if not any(
                producer != step.id and is_ancestor(producer, step.id) for producer in producers
            ):
                raise WorkflowValidationError(
                    f"Condition field '{field_path}' on step '{step.id}' has no upstream producer.",
                    details={"step_id": step.id, "field": field_path},
                )
    return [
        {"invariant": "no_autonomous_terminal_decisions", "passed": True},
        {"invariant": "assess_damage_requires_policy_ancestor", "passed": True},
        {"invariant": "checker_precedes_notify_or_is_terminal", "passed": True},
        {"invariant": "condition_fields_have_known_upstream_producers", "passed": True},
        {"invariant": "step_and_retry_bounds", "passed": True},
    ]


def validate_workflow_spec(
    spec: WorkflowSpec,
    allowed_tools: set[str] | None = None,
    *,
    enforce_safety: bool = False,
) -> list[list[WorkflowStepSpec]]:
    valid_tools = allowed_tools if allowed_tools is not None else set(TOOL_REGISTRY)
    if not 1 <= len(spec.steps) <= 25:
        raise WorkflowValidationError("Workflow must contain between 1 and 25 steps.")
    step_map: dict[str, WorkflowStepSpec] = {}
    for step in spec.steps:
        if _condition_complexity(step.condition) > 64:
            raise WorkflowValidationError(f"Condition for step '{step.id}' contains more than 64 nodes.")
        if step.id in step_map:
            raise WorkflowValidationError(f"Duplicate workflow step id '{step.id}'.")
        if step.tool not in valid_tools:
            raise WorkflowValidationError(
                f"Unknown tool '{step.tool}' in step '{step.id}'.",
                details={"allowed_tools": sorted(valid_tools)},
            )
        if not 1 <= step.retry_policy.max_attempts <= 5:
            raise WorkflowValidationError(f"Retry count for step '{step.id}' must be between 1 and 5.")
        if len(step.depends_on) != len(set(step.depends_on)):
            raise WorkflowValidationError(f"Step '{step.id}' has duplicate dependencies.")
        step_map[step.id] = step

    indegree = {sid: 0 for sid in step_map}
    dependents: dict[str, list[str]] = {sid: [] for sid in step_map}
    for step in spec.steps:
        for dependency in step.depends_on:
            if dependency == step.id:
                raise WorkflowValidationError(f"Workflow step '{step.id}' cannot depend on itself.")
            if dependency not in step_map:
                raise WorkflowValidationError(f"Step '{step.id}' references unknown dependency '{dependency}'.")
            indegree[step.id] += 1
            dependents[dependency].append(step.id)

    waves: list[list[WorkflowStepSpec]] = []
    ready = deque(sorted(sid for sid, degree in indegree.items() if degree == 0))
    visited = 0
    while ready:
        wave_ids = list(ready)
        ready.clear()
        waves.append([step_map[sid] for sid in wave_ids])
        visited += len(wave_ids)
        nxt: list[str] = []
        for sid in wave_ids:
            for child in dependents[sid]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    nxt.append(child)
        for sid in sorted(nxt):
            ready.append(sid)
    if visited != len(step_map):
        raise WorkflowValidationError("Workflow DAG contains a dependency cycle.")
    if enforce_safety:
        enforce_workflow_safety_invariants(spec)
    return waves


def _extract_threshold_inr(text: str, default: Decimal) -> Decimal:
    match = re.search(
        r"(?:INR|RS\.?|₹|above|over|exceeds?)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(lakh|lakhs|lac|lacs)?",
        text, re.I,
    )
    if match:
        amount = Decimal(match.group(1).replace(",", ""))
        if match.group(2):
            amount *= Decimal("100000")
        return amount
    lakh = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:lakh|lakhs|lac|lacs)\b", text, re.I)
    if lakh:
        return (Decimal(lakh.group(1)) * Decimal("100000")).quantize(Decimal("0.01"))
    return default


def _amount_after(pattern: str, text: str, default: Decimal) -> Decimal:
    match = re.search(
        pattern + r"\s*(?:under|below|less than|over|above|greater than|exceeds?)\s*(?:INR|RS\.?|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(lakh|lakhs|lac|lacs)?",
        text, re.I,
    )
    if not match:
        return default
    amount = Decimal(match.group(1).replace(",", ""))
    if match.group(2):
        amount *= Decimal("100000")
    return amount.quantize(Decimal("0.01"))


def _theft_fire_condition() -> WorkflowCondition:
    return WorkflowCondition(any=[
        WorkflowCondition(field="intake.incident_type", operator="==", value="theft"),
        WorkflowCondition(field="intake.incident_type", operator="==", value="fire"),
    ])


def _llm_synthesize(description: str, settings: Any | None, default_threshold: Decimal) -> WorkflowSpec | None:
    if settings is None:
        return None
    url = getattr(settings, "workflow_llm_api_url", None)
    key = getattr(settings, "ai_api_key", None) or getattr(settings, "llm_api_key", None)
    if not url or not key:
        return None
    import httpx
    response = httpx.post(
        url, timeout=30.0, headers={"Authorization": f"Bearer {key}"},
        json={
            "task": "Generate a WorkflowSpec DAG from the administrator policy using only approved tools. Never create a claim APPROVED or REJECTED transition.",
            "administrator_policy": description,
            "tool_catalog": WORKFLOW_TOOL_CATALOG,
            "workflow_spec_schema": WorkflowSpec.model_json_schema(by_alias=True),
            "default_manual_review_threshold_inr": str(default_threshold),
            "response_format": "json",
        },
    )
    response.raise_for_status()
    data = response.json()
    if isinstance(data.get("spec"), dict):
        data = data["spec"]
    return WorkflowSpec.model_validate(data)


def _condition_from_policy_phrase(phrase: str) -> tuple[WorkflowCondition, str] | None:
    lowered = phrase.lower()
    if "theft" in lowered or "fire" in lowered:
        if "theft" in lowered and "fire" in lowered:
            return _theft_fire_condition(), "intake"
        incident_type = "theft" if "theft" in lowered else "fire"
        return WorkflowCondition(field="intake.incident_type", operator="==", value=incident_type), "intake"
    if "glass" in lowered and ("only" in lowered or "windshield" in lowered):
        return WorkflowCondition(
            field="intake.detected_zones", operator="contains", value="windshield"
        ), "intake"
    if "duplicate" in lowered or "reused photo" in lowered:
        return WorkflowCondition(field="evidence.near_duplicate_photo_detected", operator="==", value=True), "evidence"
    if "missing fir" in lowered or "fir missing" in lowered:
        return WorkflowCondition(field="doc_extraction.missing_docs", operator="contains", value="FIR"), "doc_extraction"
    if "eligible" in lowered or "policy active" in lowered:
        return WorkflowCondition(field="policy_check.eligible", operator="==", value=True), "policy_check"
    if "hindi" in lowered or "language is hi" in lowered:
        return WorkflowCondition(field="intake.language", operator="==", value="hi"), "intake"
    amount = re.search(
        r"(?:estimated amount|estimate|estimated settlement|settlement|claim amount)\s*(?:is\s*)?(?:>|above|over|exceeds?|greater than)\s*(?:inr|rs\.?|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(lakh|lakhs|lac|lacs)?",
        phrase, re.I,
    )
    if amount:
        amount_value = Decimal(amount.group(1).replace(",", ""))
        if amount.group(2):
            amount_value *= Decimal("100000")
        return WorkflowCondition(
            field="assessment.settlement.net_payable_estimate", operator=">", value=str(amount_value)
        ), "assessment"
    return None


def _tools_for_action_phrase(phrase: str) -> list[str]:
    lowered = phrase.lower()
    result: list[str] = []
    if any(term in lowered for term in ("siu", "special investigation", "flag fraud", "fraud investigation")):
        result.append("flag_fraud_siu")
    if "senior surveyor" in lowered:
        result.append("assign_senior_surveyor")
    if any(term in lowered for term in ("glass fast", "fast-track glass", "fast track glass")):
        result.append("check_glass_fast_track")
    if any(term in lowered for term in ("request missing", "ask for", "require fir", "request fir")):
        result.append("request_missing_docs")
    if any(term in lowered for term in ("compliance note", "compliance annotation", "log compliance")):
        result.append("log_compliance_note")
    if any(term in lowered for term in ("notify customer", "send notification")):
        result.append("notify_customer")
    return list(dict.fromkeys(result))


def _compose_explicit_if_then_else(spec: WorkflowSpec, prompt: str, retries: int) -> None:
    """Compose explicit IF/WHEN -> THEN -> ELSE clauses into branch pairs and merge nodes."""
    clause_pattern = re.compile(
        r"\b(?:if|when)\s+(?P<condition>.+?)\s+then\s+(?P<yes>.+?)(?:\s+else\s+(?P<no>.+?))?(?=[.;]|$)",
        re.IGNORECASE,
    )
    existing_ids = {step.id for step in spec.steps}
    for clause_index, match in enumerate(clause_pattern.finditer(prompt), start=1):
        parsed = _condition_from_policy_phrase(match.group("condition"))
        if parsed is None:
            continue
        condition, producer_id = parsed
        yes_tools = _tools_for_action_phrase(match.group("yes"))
        no_phrase = match.group("no") or ""
        no_tools = _tools_for_action_phrase(no_phrase)
        if not yes_tools and not no_tools:
            continue
        if any(step.tool in yes_tools for step in spec.steps) and (
            not no_tools or any(step.tool in no_tools for step in spec.steps)
        ):
            continue

        branch_ids: list[str] = []
        branch_definitions = [
            ("then", yes_tools, condition, match.group("yes")),
            ("else", no_tools, WorkflowCondition.model_validate({"not": condition}), no_phrase),
        ]
        for branch_name, tool_names, branch_condition, action_text in branch_definitions:
            for tool_index, tool_name in enumerate(tool_names, start=1):
                base_id = "policy_" + str(clause_index) + "_" + branch_name + "_" + tool_name
                step_id = re.sub(r"[^a-zA-Z0-9_-]", "_", base_id)[:64]
                suffix = 2
                while step_id in existing_ids:
                    step_id = base_id[:58] + "_" + str(suffix)
                    suffix += 1
                existing_ids.add(step_id)
                params: dict[str, Any] = {}
                if tool_name == "flag_fraud_siu":
                    params["reason"] = action_text[:300] or "Administrator-defined SIU branch."
                elif tool_name == "assign_senior_surveyor":
                    params["reason"] = action_text[:300] or "Administrator-defined specialist assignment."
                elif tool_name == "log_compliance_note":
                    params.update({"category": "ADMIN_POLICY", "note": action_text[:500]})
                elif tool_name == "check_glass_fast_track":
                    params["max_amount_inr"] = "15000"
                spec.steps.append(WorkflowStepSpec(
                    id=step_id,
                    name=branch_name.title() + ": " + tool_name.replace("_", " "),
                    tool=tool_name,
                    depends_on=[producer_id],
                    condition=branch_condition,
                    params=params,
                    retry_policy=RetryPolicy(max_attempts=retries, backoff_multiplier=2.0),
                    on_failure="ROUTE_MANUAL_REVIEW" if tool_name in {"flag_fraud_siu", "assign_senior_surveyor"} else "CONTINUE",
                ))
                branch_ids.append(step_id)

        if len(branch_ids) >= 2:
            merge_id = "policy_" + str(clause_index) + "_merge"
            suffix = 2
            while merge_id in existing_ids:
                merge_id = "policy_" + str(clause_index) + "_merge_" + str(suffix)
                suffix += 1
            existing_ids.add(merge_id)
            spec.steps.append(WorkflowStepSpec(
                id=merge_id,
                name="Conditional branch " + str(clause_index) + " merge",
                tool="log_compliance_note",
                depends_on=branch_ids,
                branch_mode="ANY_DEP_SUCCEEDS",
                params={"category": "POLICY_BRANCH_JOIN", "note": "Conditional policy branches rejoined."},
                retry_policy=RetryPolicy(max_attempts=retries, backoff_multiplier=2.0),
                on_failure="CONTINUE",
            ))
            checker = next((step for step in spec.steps if step.tool == "checker_verify"), None)
            if checker and merge_id not in checker.depends_on:
                checker.depends_on.append(merge_id)


def compile_natural_language_workflow(
    description_nl: str,
    *,
    default_threshold: Decimal = Decimal("50000"),
    settings: Any | None = None,
) -> WorkflowSpec:
    cleaned = reject_if_malicious_workflow_prompt(description_nl)
    try:
        proposed = _llm_synthesize(cleaned, settings, default_threshold)
        if proposed is not None:
            validate_workflow_spec(proposed, enforce_safety=True)
            return proposed
    except Exception as exc:
        # Preserve offline operation but leave a safe operational breadcrumb.
        logger.warning("Workflow LLM synthesis failed; using offline compiler (%s).", type(exc).__name__)

    lowered = cleaned.lower()
    threshold = _extract_threshold_inr(cleaned, default_threshold)
    retries_match = re.search(r"\b([1-5])\s*(?:retries|retry|attempts)\b", lowered)
    retries = int(retries_match.group(1)) if retries_match else 3
    spec = default_workflow_spec(threshold)
    by_id = {step.id: step for step in spec.steps}

    if "sequential" in lowered and "parallel" not in lowered:
        by_id["policy_check"].parallel_group = None
        by_id["doc_extraction"].parallel_group = None
        by_id["doc_extraction"].depends_on = ["policy_check"]
        by_id["evidence"].parallel_group = None
        by_id["evidence"].depends_on = ["doc_extraction"]

    for step in spec.steps:
        step.retry_policy = RetryPolicy(max_attempts=retries, backoff_multiplier=2.0)
        if ("fallback to manual" in lowered or "manual review on failure" in lowered) and step.tool in {
            "extract_documents", "analyze_evidence", "assess_damage", "route_claim",
        }:
            step.on_failure = "ROUTE_MANUAL_REVIEW"

    if "only notify if eligible" in lowered or "notify only if eligible" in lowered or "notify eligible claims" in lowered:
        by_id["notify"].condition = WorkflowCondition(
            field="policy_check.eligible", operator="==", value=True
        )

    checker = by_id["checker"]
    if "theft" in lowered or "fire" in lowered:
        branch_condition = _theft_fire_condition()
        spec.steps.extend([
            WorkflowStepSpec(
                id="siu_escalation", name="Theft/Fire SIU Escalation", tool="flag_fraud_siu",
                depends_on=["doc_extraction"], condition=branch_condition,
                params={"reason": "Theft/fire incident requires SIU investigation."},
                on_failure="ROUTE_MANUAL_REVIEW",
            ),
            WorkflowStepSpec(
                id="non_siu_branch", name="Non-Theft/Fire Compliance Branch", tool="log_compliance_note",
                depends_on=["intake"], condition=WorkflowCondition.model_validate({"not": branch_condition}),
                params={"category": "BRANCH_ELSE", "note": "Non-theft/fire claim branch."},
                on_failure="CONTINUE",
            ),
            WorkflowStepSpec(
                id="investigation_merge", name="Merge SIU and non-SIU branches", tool="log_compliance_note",
                depends_on=["siu_escalation", "non_siu_branch"], branch_mode="ANY_DEP_SUCCEEDS",
                params={"category": "BRANCH_MERGE", "note": "Conditional investigation branches merged."},
            ),
        ])
        checker.depends_on.append("investigation_merge")

    if "glass" in lowered and any(term in lowered for term in ("fast-track", "fast track", "under 15000", "under inr 15,000", "under ₹15,000")):
        glass_condition = WorkflowCondition(all=[
            WorkflowCondition(field="intake.detected_zones", operator="contains", value="windshield"),
            WorkflowCondition(field="doc_extraction.repair_estimate_amount", operator="<", value="15000"),
        ])
        by_id["evidence"].depends_on = ["doc_extraction"]
        by_id["evidence"].condition = WorkflowCondition.model_validate({"not": glass_condition})
        by_id["assessment"].branch_mode = "ANY_DEP_SUCCEEDS"
        spec.steps.append(WorkflowStepSpec(
            id="glass_fast_track", name="Glass Fast-Track Candidate", tool="check_glass_fast_track",
            depends_on=["assessment"], condition=glass_condition,
            params={"max_amount_inr": "15000"}, on_failure="ROUTE_MANUAL_REVIEW",
        ))
        checker.depends_on.append("glass_fast_track")

    if "senior surveyor" in lowered or "senior_surveyor" in lowered:
        senior_threshold = _amount_after(
            r"(?:estimate|estimated settlement|settlement|claim|amount)", cleaned, threshold
        )
        spec.steps.append(WorkflowStepSpec(
            id="senior_surveyor", name="High-Value Senior Surveyor Assignment",
            tool="assign_senior_surveyor", depends_on=["assessment"],
            condition=WorkflowCondition(
                field="assessment.settlement.net_payable_estimate", operator=">", value=str(senior_threshold)
            ),
            params={"reason": f"Estimated amount exceeds INR {senior_threshold}."},
            on_failure="ROUTE_MANUAL_REVIEW",
        ))
        checker.depends_on.append("senior_surveyor")

    if any(term in lowered for term in ("missing documents", "missing docs", "require fir")):
        spec.steps.append(WorkflowStepSpec(
            id="request_missing_docs", name="Targeted Missing Documents Request",
            tool="request_missing_docs", depends_on=["doc_extraction"],
            condition=WorkflowCondition(field="doc_extraction.missing_docs", operator="exists"),
            on_failure="CONTINUE",
        ))
        checker.depends_on.append("request_missing_docs")

    if any(term in lowered for term in ("compliance note", "compliance annotation", "log compliance")):
        spec.steps.append(WorkflowStepSpec(
            id="compliance_note", name="Structured Compliance Annotation", tool="log_compliance_note",
            depends_on=["checker"],
            params={"category": "ADMIN_POLICY", "note": "Administrator-defined compliance checkpoint"},
            on_failure="CONTINUE",
        ))
        by_id["notify"].depends_on = ["compliance_note"]

    # Apply the requested retry policy to every generated step, including tools
    # inserted from conditional NL clauses after the default DAG was created.
    for step in spec.steps:
        step.retry_policy = RetryPolicy(max_attempts=retries, backoff_multiplier=2.0)
    _compose_explicit_if_then_else(spec, cleaned, retries)
    validate_workflow_spec(spec, enforce_safety=True)
    return spec


def workflow_tool_catalog() -> list[dict[str, Any]]:
    return [dict(item) for item in WORKFLOW_TOOL_CATALOG]
