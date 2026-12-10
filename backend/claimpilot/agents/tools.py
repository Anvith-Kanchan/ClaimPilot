"""Typed, bounded Agent Tools & Independent Checker Agent for ClaimPilot.

Design Principles:
- Every tool validates inputs and emits strict Pydantic-validated JSON dictionaries.
- Zero autonomous payouts: no tool may ever transition a claim to APPROVED or REJECTED.
- All financial math delegates strictly to domain.irdai_rules (Decimal).
- Prompt injection patterns in customer descriptions are quarantined and flagged for the Checker.
- Supports deterministic simulated transient failures for retry & resume verification.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Callable, Literal

from claimpilot.agents.bilingual import (
    INCIDENT_TYPE_KEYWORDS,
    MODERATE_KEYWORDS,
    SEVERE_KEYWORDS,
    ZONE_KEYWORDS,
    detect_language,
    intake_acknowledgment,
    status_notification,
)
from claimpilot.agents.intelligence import assess_claim_damage, analyze_photo_evidence, extract_document_evidence
from claimpilot.domain.enums import (
    CheckerVerdict,
    ClaimStatus,
    DocumentType,
    Language,
    PartCategory,
)
from claimpilot.domain.exceptions import TransientToolError
from claimpilot.domain.irdai_rules import (
    calculate_irdai_settlement,
    q2,
    verify_policy_coverage,
)
from claimpilot.domain.schemas import (
    CheckerFinding,
    CheckerReportOutput,
    DamageLineItemInput,
    IntakeAgentOutput,
    RoutingOutput,
)
from claimpilot.security.sanitizer import inspect_and_sanitize_text

# Calibrated Indian private-car benchmark repair costs (parts + labor, INR, pre-GST)
ZONE_REPAIR_CATALOG: dict[str, tuple[str, PartCategory, Decimal, Decimal]] = {
    "front_bumper": ("Front Bumper Assembly", PartCategory.PLASTIC_RUBBER, Decimal("12000.00"), Decimal("3500.00")),
    "rear_bumper": ("Rear Bumper Assembly", PartCategory.PLASTIC_RUBBER, Decimal("11000.00"), Decimal("3000.00")),
    "headlamp": ("LED Headlamp Unit", PartCategory.PLASTIC_RUBBER, Decimal("14000.00"), Decimal("1500.00")),
    "windshield": ("Front Laminated Windshield", PartCategory.GLASS, Decimal("12000.00"), Decimal("2500.00")),
    "bonnet": ("Bonnet Hood Panel", PartCategory.METAL, Decimal("22000.00"), Decimal("6000.00")),
    "left_door": ("Left Door Shell & Paint", PartCategory.METAL, Decimal("24000.00"), Decimal("7000.00")),
    "right_door": ("Right Door Shell & Paint", PartCategory.METAL, Decimal("24000.00"), Decimal("7000.00")),
    "fender": ("Front Fender Panel", PartCategory.METAL, Decimal("11000.00"), Decimal("3500.00")),
    "side_mirror": ("ORVM Side Mirror Assembly", PartCategory.PLASTIC_RUBBER, Decimal("5500.00"), Decimal("1000.00")),
    "engine_bay": ("Engine Bay & Radiator Assembly", PartCategory.METAL, Decimal("140000.00"), Decimal("25000.00")),
    "chassis": ("Front Chassis Rail Structural Repair", PartCategory.METAL, Decimal("180000.00"), Decimal("40000.00")),
    "airbag": ("Dual Airbag & SRS Module", PartCategory.PLASTIC_RUBBER, Decimal("45000.00"), Decimal("8000.00")),
}

REG_NO_RE = re.compile(r"\b[A-Z]{2}\s?\d{1,2}\s?[A-Z]{1,3}\s?\d{4}\b")
INR_AMOUNT_RE = re.compile(r"(?:INR|RS\.?|₹)\s*([0-9][0-9,]*(?:\.\d{1,2})?)", re.IGNORECASE)


@dataclass
class ToolContext:
    claim: dict[str, Any]
    policy: dict[str, Any]
    documents: list[dict[str, Any]]
    repo: Any = None
    settings: Any = None
    trace_id: str = "trace-local"
    step_outputs: dict[str, Any] = field(default_factory=dict)
    simulate_failures: dict[str, int] = field(default_factory=dict)
    current_step_id: str | None = None
    _sim_lock: threading.Lock = field(default_factory=threading.Lock)
    storage: Any = None

    @property
    def state(self) -> dict[str, Any]:
        return self.step_outputs

    def consume_simulated_failure(self, tool_name: str) -> None:
        with self._sim_lock:
            for key in (self.current_step_id, tool_name):
                if key and self.simulate_failures.get(key, 0) > 0:
                    self.simulate_failures[key] -= 1
                    raise TransientToolError(
                        f"Simulated transient failure in step/tool '{key}' "
                        f"(remaining injected failures: {self.simulate_failures[key]})."
                    )


def _detect_zones(text: str, existing_zones: list[str] | None = None) -> list[str]:
    lowered = (text or "").lower()
    detected: list[str] = []
    for z in existing_zones or []:
        if z in ZONE_REPAIR_CATALOG and z not in detected:
            detected.append(z)
    for zone, keywords in ZONE_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            if zone not in detected:
                detected.append(zone)
    if not detected:
        detected.append("front_bumper")
    return detected


def _detect_incident_type(text: str) -> str:
    lowered = (text or "").lower()
    for itype, keywords in INCIDENT_TYPE_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return itype
    return "collision"


def _required_docs_for_claim(
    *,
    incident_type: str,
    third_party_involved: bool,
    police_report_needed: bool,
) -> list[str]:
    docs = [
        DocumentType.RC.value,
        DocumentType.DRIVING_LICENSE.value,
        DocumentType.DAMAGE_PHOTO.value,
    ]
    if third_party_involved or police_report_needed or incident_type in {"theft", "fire"}:
        docs.append(DocumentType.FIR.value)
    return docs


# 1. Intake & Bilingual Triage Agent
def intake_extract(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("intake_extract")
    raw_desc = str(ctx.claim.get("incident_description", ""))
    san = inspect_and_sanitize_text(raw_desc)
    sanitized_desc = san.cleaned_text
    inj_flagged = san.flagged
    matched_rules = san.matched_rules

    preferred_lang = ctx.claim.get("language") or "en"
    lang = detect_language(sanitized_desc, preferred=preferred_lang)

    detected_zones = _detect_zones(sanitized_desc, ctx.claim.get("damaged_zones") or [])
    incident_type = _detect_incident_type(sanitized_desc)
    lowered = sanitized_desc.lower()

    third_party = bool(ctx.claim.get("third_party_involved")) or any(
        w in lowered for w in ("third party", "other car", "pedestrian", "bike", "तीसरे पक्ष", "अन्य वाहन")
    )
    police_needed = third_party or incident_type in {"theft", "fire"}

    severity: Literal["minor", "moderate", "severe", "total_loss"]
    if any(k in lowered for k in SEVERE_KEYWORDS) or len(detected_zones) >= 4:
        severity = "severe"
    elif any(k in lowered for k in MODERATE_KEYWORDS) or len(detected_zones) >= 2:
        severity = "moderate"
    else:
        severity = "minor"

    required_docs = _required_docs_for_claim(
        incident_type=incident_type,
        third_party_involved=third_party,
        police_report_needed=police_needed,
    )
    uploaded_types = {d.get("doc_type") for d in ctx.documents}
    missing_docs = [d for d in required_docs if d not in uploaded_types]

    follow_ups: list[str] = []
    if third_party:
        follow_ups.append(
            "क्या पुलिस FIR दर्ज की गई है?" if lang == Language.HI else "Has a police FIR been registered for the third-party involvement?"
        )
    if not ctx.claim.get("drivable", True):
        follow_ups.append(
            "क्या वाहन को टोइंग (towing) की आवश्यकता है?" if lang == Language.HI else "Does the vehicle require towing to a network garage?"
        )

    reply = intake_acknowledgment(
        language=lang.value,
        claim_number=str(ctx.claim.get("claim_number", "CLM-PENDING")),
        detected_zones=detected_zones,
        missing_docs=missing_docs,
        follow_ups=follow_ups,
        injection_flagged=inj_flagged,
    )

    keywords = sorted({z.replace("_", " ") for z in detected_zones} | {incident_type})
    out = IntakeAgentOutput(
        incident_type=incident_type,
        severity=severity,
        detected_zones=detected_zones,
        third_party_involved=third_party,
        police_report_needed=police_needed,
        extracted_keywords=keywords,
        follow_up_questions=follow_ups,
        language=lang,
        confidence=0.92 if not inj_flagged else 0.78,
        assistant_reply=reply,
        injection_flagged=inj_flagged,
        matched_injection_rules=matched_rules,
    )
    return out.model_dump(mode="json")


# 2. Deterministic Policy Verification Tool
def verify_policy(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("verify_policy")
    pol = ctx.policy
    incident_dt = date.fromisoformat(str(ctx.claim["incident_date"])[:10])
    valid_from = date.fromisoformat(str(pol["valid_from"])[:10])
    valid_to = date.fromisoformat(str(pol["valid_to"])[:10])

    result = verify_policy_coverage(
        policy_status=str(pol["status"]),
        coverage_type=str(pol["coverage_type"]),
        valid_from=valid_from,
        valid_to=valid_to,
        incident_date=incident_dt,
        claim_is_own_damage=True,
        policy_number=str(pol.get("policy_number", "")),
        idv_amount=Decimal(str(pol["idv_amount"])),
        zero_dep_addon=bool(pol.get("zero_dep_addon", False)),
        consumables_addon=bool(pol.get("consumables_addon", False)),
        engine_cc=int(pol["engine_cc"]),
        voluntary_deductible=Decimal(str(pol.get("voluntary_deductible", "0.00"))),
        vehicle_year=int(pol["vehicle_year"]),
    )
    return result.model_dump(mode="json")


# 3. Document Extraction & Completeness Tool
def extract_documents(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("extract_documents")
    intake = ctx.step_outputs.get("intake", {})
    required = _required_docs_for_claim(
        incident_type=intake.get("incident_type", ctx.claim.get("incident_type", "collision")),
        third_party_involved=bool(intake.get("third_party_involved", ctx.claim.get("third_party_involved", False))),
        police_report_needed=bool(intake.get("police_report_needed", False)),
    )
    return extract_document_evidence(ctx, required)


# 4. Photo & Evidence Integrity Tool
def analyze_evidence(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("analyze_evidence")
    return analyze_photo_evidence(ctx)


# 5. Deterministic Damage Assessment & IRDAI Settlement Calculator
def assess_damage(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("assess_damage")
    return assess_claim_damage(ctx)


# 6. Deterministic Routing Tool (NEVER approves or rejects)
def route_claim(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("route_claim")
    policy_check = ctx.step_outputs.get("policy_check", {})
    doc_check = ctx.step_outputs.get("doc_extraction", {})
    assessment = ctx.step_outputs.get("assessment", {})
    evidence = ctx.step_outputs.get("evidence", {})
    settlement = assessment.get("settlement", {})

    threshold = Decimal(
        str(
            params.get(
                "manual_review_threshold_inr",
                getattr(ctx.settings, "manual_review_threshold_inr", Decimal("50000")),
            )
        )
    )
    net_payable = Decimal(str(settlement.get("net_payable_estimate", "0.00")))
    missing_docs = list(doc_check.get("missing_docs") or [])
    eligible = bool(policy_check.get("eligible", True))
    ctl = bool(settlement.get("constructive_total_loss", False))
    dup = bool(evidence.get("duplicate_hash_detected", False))

    reasons: list[str] = []
    if not eligible:
        next_status = ClaimStatus.INELIGIBLE
        route = "INELIGIBLE_REVIEW_QUEUE"
        priority = "NORMAL"
        reasons.extend(policy_check.get("reasons") or ["Policy is not eligible for own-damage claim."])
    elif missing_docs:
        next_status = ClaimStatus.DOCS_REQUIRED
        route = "CUSTOMER_DOCUMENT_COLLECTION"
        priority = "NORMAL"
        reasons.append(f"Awaiting required documents: {', '.join(missing_docs)}")
    elif net_payable > threshold or ctl or dup:
        next_status = ClaimStatus.HIGH_VALUE_REVIEW
        route = "SENIOR_SURVEYOR_ADMIN_QUEUE"
        priority = "CRITICAL" if (ctl or dup) else "HIGH"
        if net_payable > threshold:
            reasons.append(f"Estimated payout INR {net_payable} exceeds manual review threshold INR {threshold}.")
        if ctl:
            reasons.append("Constructive Total Loss (>75% IDV) requires senior surveyor review.")
        if dup:
            reasons.append("Duplicate evidence photo hash flagged for fraud review.")
    else:
        next_status = ClaimStatus.AWAITING_REVIEW
        route = "STANDARD_HANDLER_QUEUE"
        priority = "NORMAL"
        reasons.append("All automated checks passed; routed for mandatory human handler decision.")

    out = RoutingOutput(
        next_status=next_status,
        route=route,
        reasons=reasons,
        requires_human_review=True,
        priority=priority,  # type: ignore[arg-type]
    )
    return out.model_dump(mode="json")


# 7. Independent Checker Agent (Audit, Math Re-verification, Fraud & Prompt Injection Guard)
def checker_verify(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("checker_verify")
    intake = ctx.step_outputs.get("intake", {})
    policy_check = ctx.step_outputs.get("policy_check", {})
    doc_check = ctx.step_outputs.get("doc_extraction", {})
    evidence = ctx.step_outputs.get("evidence", {})
    assessment = ctx.step_outputs.get("assessment", {})
    routing = ctx.step_outputs.get("routing", {})

    findings: list[CheckerFinding] = []
    math_verified = True

    # 1. Check prompt injection quarantine
    if intake.get("injection_flagged"):
        rules = intake.get("matched_injection_rules") or []
        findings.append(
            CheckerFinding(
                code="PROMPT_INJECTION_ATTEMPT",
                severity="BLOCK",
                message=f"Potential prompt injection detected in customer text ({', '.join(rules) or 'suspicious pattern'}). Human review mandatory.",
            )
        )

    # 2. Check duplicate photo hash (within claim or cross-claim fraud indicator)
    if evidence.get("duplicate_hash_detected") or any(
        match.get("type") in {"within_claim", "cross_claim"}
        for match in evidence.get("duplicate_matches", [])
    ):
        findings.append(
            CheckerFinding(
                code="DUPLICATE_PHOTO_HASH",
                severity="BLOCK",
                message="Duplicate damage photograph SHA-256 hash detected. Suspected reused evidence; senior override required.",
            )
        )

    for mismatch in doc_check.get("policy_mismatches", []):
        findings.append(CheckerFinding(
            code="RC_POLICY_MISMATCH", severity="BLOCK",
            message=f"RC registration {mismatch.get('document_registration')} does not match policy vehicle {mismatch.get('policy_registration')}.",
        ))
    for expired in doc_check.get("expired_dl_documents", []):
        findings.append(CheckerFinding(
            code="EXPIRED_DRIVING_LICENSE", severity="BLOCK",
            message=f"Driving licence expired on {expired.get('valid_until')} before the incident date.",
        ))
    if evidence.get("near_duplicate_photo_detected"):
        findings.append(CheckerFinding(
            code="NEAR_DUPLICATE_PHOTO_PHASH", severity="BLOCK",
            message="Perceptually similar damage evidence was detected; fraud review is required.",
        ))
    if evidence.get("claim_zone_discrepancies"):
        findings.append(CheckerFinding(
            code="VISION_CLAIM_ZONE_DISCREPANCY", severity="WARNING",
            message="Vision-suggested evidence zones differ from the customer's claimed damage zones.",
        ))
    if evidence.get("low_quality_document_ids"):
        findings.append(CheckerFinding(
            code="LOW_IMAGE_QUALITY", severity="WARNING",
            message="One or more submitted damage photographs may be too small, blurred, over/under-exposed or unreadable.",
        ))

    # 3. Independent policy re-verification
    incident_dt = date.fromisoformat(str(ctx.claim["incident_date"])[:10])
    recheck_pol = verify_policy_coverage(
        policy_status=str(ctx.policy["status"]),
        coverage_type=str(ctx.policy["coverage_type"]),
        valid_from=date.fromisoformat(str(ctx.policy["valid_from"])[:10]),
        valid_to=date.fromisoformat(str(ctx.policy["valid_to"])[:10]),
        incident_date=incident_dt,
        claim_is_own_damage=True,
        policy_number=str(ctx.policy.get("policy_number", "")),
        idv_amount=Decimal(str(ctx.policy["idv_amount"])),
        zero_dep_addon=bool(ctx.policy.get("zero_dep_addon", False)),
        consumables_addon=bool(ctx.policy.get("consumables_addon", False)),
        engine_cc=int(ctx.policy["engine_cc"]),
        voluntary_deductible=Decimal(str(ctx.policy.get("voluntary_deductible", "0.00"))),
        vehicle_year=int(ctx.policy["vehicle_year"]),
    )
    if bool(policy_check.get("eligible", True)) != recheck_pol.eligible:
        findings.append(
            CheckerFinding(
                code="POLICY_ELIGIBILITY_MISMATCH",
                severity="BLOCK",
                message="Policy eligibility output disagreed with independent deterministic policy verification.",
            )
        )
    elif not recheck_pol.eligible:
        findings.append(
            CheckerFinding(
                code="POLICY_INELIGIBLE",
                severity="BLOCK",
                message="; ".join(recheck_pol.reasons),
            )
        )

    # 4. Independent IRDAI settlement math re-verification
    raw_items = assessment.get("line_items") or []
    claimed_settlement = assessment.get("settlement") or {}
    if raw_items and claimed_settlement:
        parsed_items = [
            DamageLineItemInput(
                zone=str(it.get("zone", "general")),
                part_name=str(it.get("part_name", "Part")),
                category=PartCategory(str(it["category"])),
                parts_cost=Decimal(str(it["parts_cost"])),
                labor_cost=Decimal(str(it.get("labor_cost", "0.00"))),
            )
            for it in raw_items
        ]
        expected = calculate_irdai_settlement(
            items=parsed_items,
            engine_cc=int(ctx.policy["engine_cc"]),
            vehicle_year=int(ctx.policy["vehicle_year"]),
            incident_year=incident_dt.year,
            idv_amount=Decimal(str(ctx.policy["idv_amount"])),
            zero_dep_addon=bool(ctx.policy.get("zero_dep_addon", False)),
            consumables_addon=bool(ctx.policy.get("consumables_addon", False)),
            voluntary_deductible=Decimal(str(ctx.policy.get("voluntary_deductible", "0.00"))),
            eligible=recheck_pol.eligible,
        )
        claimed_net = q2(Decimal(str(claimed_settlement.get("net_payable_estimate", "0.00"))))
        if claimed_net != expected.net_payable_estimate:
            math_verified = False
            findings.append(
                CheckerFinding(
                    code="SETTLEMENT_MATH_MISMATCH",
                    severity="BLOCK",
                    message=(
                        f"Independent IRDAI recalculation (INR {expected.net_payable_estimate}) "
                        f"does not match assessed net payable (INR {claimed_net})."
                    ),
                )
            )
        elif expected.constructive_total_loss:
            findings.append(
                CheckerFinding(
                    code="CONSTRUCTIVE_TOTAL_LOSS",
                    severity="WARNING",
                    message="Repair estimate exceeds 75% of IDV; Constructive Total Loss review required.",
                )
            )

        threshold = Decimal(str(getattr(ctx.settings, "manual_review_threshold_inr", Decimal("50000"))))
        if expected.net_payable_estimate > threshold:
            findings.append(
                CheckerFinding(
                    code="HIGH_VALUE_THRESHOLD",
                    severity="WARNING",
                    message=f"Estimated payout INR {expected.net_payable_estimate} exceeds INR {threshold} threshold.",
                )
            )

    # 5. Routing safety invariant check (agents cannot self-approve/reject)
    routed_status = str(routing.get("next_status", ""))
    if routed_status in {ClaimStatus.APPROVED.value, ClaimStatus.REJECTED.value}:
        findings.append(
            CheckerFinding(
                code="AUTONOMOUS_DECISION_BLOCKED",
                severity="BLOCK",
                message="Automated routing attempted terminal APPROVED/REJECTED transition without human approval.",
            )
        )

    # 6. Missing docs notice
    missing_docs = doc_check.get("missing_docs") or []
    if missing_docs:
        findings.append(
            CheckerFinding(
                code="MISSING_DOCUMENTS",
                severity="WARNING",
                message=f"Pending mandatory documents: {', '.join(missing_docs)}.",
            )
        )

    # 7. AI confidence floor check
    min_conf = float(getattr(ctx.settings, "min_ai_confidence", 0.75))
    confs = [
        float(step_out["confidence"])
        for step_out in (intake, policy_check, doc_check, evidence, assessment)
        if isinstance(step_out, dict) and isinstance(step_out.get("confidence"), (int, float))
    ]
    overall_conf = round(min(confs), 2) if confs else 0.90
    if overall_conf < min_conf and not any(f.code == "DUPLICATE_PHOTO_HASH" for f in findings):
        findings.append(
            CheckerFinding(
                code="LOW_CONFIDENCE",
                severity="WARNING",
                message=f"Minimum step confidence ({overall_conf:.2f}) is below threshold ({min_conf:.2f}).",
            )
        )

    has_block = any(f.severity == "BLOCK" for f in findings)
    has_warn = any(f.severity == "WARNING" for f in findings)
    if has_block:
        verdict = CheckerVerdict.BLOCK
        summary = "Checker BLOCKED autonomous progression due to critical policy, math, or integrity findings."
    elif has_warn:
        verdict = CheckerVerdict.FLAG
        summary = "Checker FLAGGED items requiring elevated human attention before approval."
    else:
        verdict = CheckerVerdict.PASS
        summary = "All policy, document, evidence, and IRDAI math invariants verified cleanly."

    report = CheckerReportOutput(
        verdict=verdict,
        summary=summary,
        overall_confidence=overall_conf,
        findings=findings,
        math_verified=math_verified,
        human_review_mandatory=True,
    )
    return report.model_dump(mode="json")


# 8. Bilingual Customer Notification Tool
def notify_customer(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("notify_customer")
    intake = ctx.step_outputs.get("intake", {})
    routing = ctx.step_outputs.get("routing", {})
    doc_check = ctx.step_outputs.get("doc_extraction", {})
    assessment = ctx.step_outputs.get("assessment", {})
    settlement = assessment.get("settlement", {})

    lang = str(intake.get("language") or ctx.claim.get("language") or "en")
    status = str(routing.get("next_status") or ctx.claim.get("status") or ClaimStatus.AWAITING_REVIEW.value)
    reasons = routing.get("reasons") or []
    title, body = status_notification(
        language=lang,
        claim_number=str(ctx.claim.get("claim_number", "CLM")),
        status=status,
        net_payable=str(settlement.get("net_payable_estimate", "0.00")),
        missing_docs=list(doc_check.get("missing_docs") or []),
        reason="; ".join(reasons) if reasons else None,
    )

    if ctx.repo is not None and hasattr(ctx.repo, "add_notification"):
        ctx.repo.add_notification(
            claim_id=ctx.claim["id"],
            user_id=ctx.claim["customer_id"],
            language=lang,
            title=title,
            body=body,
        )

    return {
        "language": lang,
        "status": status,
        "title": title,
        "body": body,
        "delivered": True,
    }


def _workflow_tool_audit(ctx: ToolContext, event_type: str, payload: dict[str, Any]) -> None:
    if ctx.repo is not None:
        ctx.repo.append_audit(
            claim_id=ctx.claim.get("id"), actor_id=None, actor_role="SYSTEM",
            event_type=event_type, payload=payload, trace_id=ctx.trace_id,
        )


def request_missing_docs(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    """Send a targeted bilingual in-app nudge for missing mandatory documents."""
    missing = list(ctx.step_outputs.get("doc_extraction", {}).get("missing_docs") or [])
    requested = params.get("document_types")
    if isinstance(requested, list):
        missing = [doc for doc in missing if doc in requested]
    language = str(ctx.claim.get("language", "en")).lower()
    if language == "hi":
        title = "दावे के लिए अतिरिक्त दस्तावेज़ आवश्यक हैं"
        body = "कृपया आगे की प्रक्रिया के लिए ये दस्तावेज़ अपलोड करें: " + ", ".join(missing)
    else:
        title = "Additional claim documents required"
        body = "Please upload these documents so we can continue processing: " + ", ".join(missing)
    if missing and ctx.repo is not None:
        ctx.repo.add_notification(
            claim_id=ctx.claim["id"], user_id=ctx.claim["customer_id"],
            language=language, title=title, body=body,
        )
    result = {"requested_documents": missing, "delivered": bool(missing)}
    _workflow_tool_audit(ctx, "MISSING_DOCUMENT_NUDGE_REQUESTED", result)
    return {**result, "confidence": 1.0}


def flag_fraud_siu(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    """Persist an SIU escalation and urgent priority without deciding the claim."""
    reason = str(params.get("reason") or "Rule-based investigation signal")[:500]
    row = None
    if ctx.repo is not None:
        row = ctx.repo.create_claim_escalation(
            claim_id=ctx.claim["id"], escalation_type="SIU",
            priority="URGENT", reason=reason, trace_id=ctx.trace_id,
        )
        ctx.repo.update_claim(ctx.claim["id"], {"priority": "URGENT"})
    result = {
        "escalation_id": row.get("id") if row else None,
        "queue": "SPECIAL_INVESTIGATION_UNIT", "priority": "URGENT",
        "reason": reason, "requires_human_investigation": True, "created": True,
    }
    _workflow_tool_audit(ctx, "FRAUD_SIU_ESCALATION_CREATED", result)
    return {**result, "confidence": 0.95}


def assign_senior_surveyor(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    """Create a human assignment request to the senior surveyor queue."""
    reason = str(params.get("reason") or "High-value or complex damage assessment")[:500]
    row = None
    if ctx.repo is not None:
        row = ctx.repo.create_claim_assignment(
            claim_id=ctx.claim["id"], queue="SENIOR_SURVEYOR",
            reason=reason, trace_id=ctx.trace_id,
        )
    result = {
        "assignment_id": row.get("id") if row else None,
        "queue": "SENIOR_SURVEYOR", "reason": reason,
        "status": "PENDING_ASSIGNMENT", "human_assignment_required": True,
    }
    _workflow_tool_audit(ctx, "SENIOR_SURVEYOR_ASSIGNMENT_REQUESTED", result)
    return {**result, "confidence": 1.0}


def check_glass_fast_track(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a glass fast-track candidate; human approval is always required."""
    zones = list(ctx.step_outputs.get("intake", {}).get("detected_zones")
                 or ctx.claim.get("damaged_zones") or [])
    settlement = ctx.step_outputs.get("assessment", {}).get("settlement", {}).get("net_payable_estimate")
    threshold = Decimal(str(params.get("max_amount_inr", "15000")))
    try:
        amount = Decimal(str(settlement))
    except Exception:
        amount = None
    glass_only = bool(zones) and set(zones).issubset({"windshield", "glass"})
    candidate = bool(glass_only and amount is not None and amount <= threshold)
    result = {
        "eligible_candidate": candidate, "glass_only": glass_only,
        "estimated_amount_inr": str(amount) if amount is not None else None,
        "threshold_inr": str(threshold), "human_approval_required": True,
    }
    _workflow_tool_audit(ctx, "GLASS_FAST_TRACK_EVALUATED", result)
    return {**result, "confidence": 0.95}


def log_compliance_note(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    """Persist a structured compliance annotation."""
    note = {
        "reference": str(params.get("reference") or "CLAIMPILOT_REVIEW")[:100],
        "category": str(params.get("category") or "PROCESS_CONTROL")[:80],
        "note": str(params.get("note") or "Workflow compliance checkpoint")[:1000],
    }
    row = None
    if ctx.repo is not None:
        row = ctx.repo.create_compliance_note(
            claim_id=ctx.claim["id"], reference=note["reference"],
            category=note["category"], note=note["note"], trace_id=ctx.trace_id,
        )
    result = {**note, "note_id": row.get("id") if row else None, "recorded": True,
              "human_review_required": True}
    _workflow_tool_audit(ctx, "COMPLIANCE_NOTE_RECORDED", result)
    return {**result, "confidence": 1.0}


WORKFLOW_TOOL_CATALOG: list[dict[str, Any]] = [
    {"name": "intake_extract", "category": "intake", "description": "Extract incident attributes from FNOL.",
     "inputs": ["claim.incident_description"], "outputs": ["intake.incident_type", "intake.detected_zones", "intake.language"], "params_schema": {}},
    {"name": "verify_policy", "category": "policy", "description": "Deterministically verify policy dates and coverage.",
     "inputs": ["policy", "claim.incident_date"], "outputs": ["policy_check.eligible", "policy_check.reason"], "params_schema": {}},
    {"name": "extract_documents", "category": "documents", "description": "Extract documents and identify missing evidence.",
     "inputs": ["claim.documents"], "outputs": ["doc_extraction.missing_docs", "doc_extraction.policy_mismatches"], "params_schema": {}},
    {"name": "analyze_evidence", "category": "evidence", "description": "Validate photos, duplicates, quality and damage zones.",
     "inputs": ["claim.damage_photos"], "outputs": ["evidence.near_duplicate_photo_detected", "evidence.vision_detected_zones"], "params_schema": {}},
    {"name": "assess_damage", "category": "assessment", "description": "Calculate a provisional estimate using deterministic IRDAI rules.",
     "inputs": ["policy_check", "doc_extraction", "evidence"], "outputs": ["assessment.settlement.net_payable_estimate"], "params_schema": {}},
    {"name": "route_claim", "category": "routing", "description": "Recommend a non-terminal processing route.",
     "inputs": ["assessment"], "outputs": ["routing.next_status", "routing.reasons"], "params_schema": {"manual_review_threshold_inr": "decimal"}},
    {"name": "checker_verify", "category": "governance", "description": "Independently verify processing and governance invariants.",
     "inputs": ["policy_check", "doc_extraction", "evidence", "assessment", "routing"], "outputs": ["checker.verdict"], "params_schema": {}},
    {"name": "notify_customer", "category": "communication", "description": "Send a localized claim progress update.",
     "inputs": ["routing", "doc_extraction"], "outputs": ["notify.delivered"], "params_schema": {}},
    {"name": "request_missing_docs", "category": "communication", "description": "Send a targeted bilingual missing-document nudge.",
     "inputs": ["doc_extraction.missing_docs"], "outputs": ["missing_doc_nudge.requested_documents"], "params_schema": {"document_types": "string[]"}},
    {"name": "flag_fraud_siu", "category": "investigation", "description": "Create an SIU escalation and raise queue priority.",
     "inputs": ["intake", "doc_extraction", "evidence"], "outputs": ["siu_escalation.queue", "siu_escalation.priority"], "params_schema": {"reason": "string"}},
    {"name": "assign_senior_surveyor", "category": "assignment", "description": "Request human assignment to the senior surveyor queue.",
     "inputs": ["assessment"], "outputs": ["senior_surveyor.status"], "params_schema": {"reason": "string"}},
    {"name": "check_glass_fast_track", "category": "routing", "description": "Evaluate a glass-only candidate; never approves a claim.",
     "inputs": ["intake", "assessment"], "outputs": ["glass_fast_track.eligible_candidate"], "params_schema": {"max_amount_inr": "decimal"}},
    {"name": "log_compliance_note", "category": "compliance", "description": "Write a structured compliance annotation.",
     "inputs": ["claim", "workflow"], "outputs": ["compliance_note.recorded"], "params_schema": {"reference": "string", "category": "string", "note": "string"}},
]


ToolFn = Callable[[ToolContext, dict[str, Any]], dict[str, Any]]

TOOL_REGISTRY: dict[str, ToolFn] = {
    "intake_extract": intake_extract,
    "verify_policy": verify_policy,
    "extract_documents": extract_documents,
    "analyze_evidence": analyze_evidence,
    "assess_damage": assess_damage,
    "route_claim": route_claim,
    "checker_verify": checker_verify,
    "notify_customer": notify_customer,
    "request_missing_docs": request_missing_docs,
    "flag_fraud_siu": flag_fraud_siu,
    "assign_senior_surveyor": assign_senior_surveyor,
    "check_glass_fast_track": check_glass_fast_track,
    "log_compliance_note": log_compliance_note,
}

# Backward-compatible aliases
tool_intake_extract = intake_extract
tool_verify_policy = verify_policy
tool_extract_documents = extract_documents
tool_analyze_evidence = analyze_evidence
tool_assess_damage = assess_damage
tool_route_claim = route_claim
tool_checker_verify = checker_verify
tool_notify_customer = notify_customer


TOOL_STATE_KEYS: dict[str, str] = {
    "intake_extract": "intake",
    "verify_policy": "policy_check",
    "extract_documents": "doc_extraction",
    "analyze_evidence": "evidence",
    "assess_damage": "assessment",
    "route_claim": "routing",
    "checker_verify": "checker",
    "notify_customer": "notify",
    "request_missing_docs": "missing_doc_nudge",
    "flag_fraud_siu": "siu_escalation",
    "assign_senior_surveyor": "senior_surveyor",
    "check_glass_fast_track": "glass_fast_track",
    "log_compliance_note": "compliance_note",
}
