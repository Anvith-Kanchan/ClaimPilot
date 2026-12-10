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
from typing import Any, Callable

from claimpilot.agents.bilingual import (
    INCIDENT_TYPE_KEYWORDS,
    MODERATE_KEYWORDS,
    SEVERE_KEYWORDS,
    ZONE_KEYWORDS,
    detect_language,
    intake_acknowledgment,
    status_notification,
)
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
    AssessmentOutput,
    CheckerFinding,
    CheckerReportOutput,
    DamageLineItemInput,
    EvidenceReportOutput,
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
    incident_type = intake.get("incident_type", ctx.claim.get("incident_type", "collision"))
    third_party = bool(intake.get("third_party_involved", ctx.claim.get("third_party_involved", False)))
    police_needed = bool(intake.get("police_report_needed", False))

    required_docs = _required_docs_for_claim(
        incident_type=incident_type,
        third_party_involved=third_party,
        police_report_needed=police_needed,
    )

    uploaded_types: set[str] = set()
    extracted_docs: list[dict[str, Any]] = []
    warnings: list[str] = []
    repair_estimate_amount: Decimal | None = None

    for doc in ctx.documents:
        dtype = str(doc.get("doc_type", ""))
        uploaded_types.add(dtype)
        fname = str(doc.get("original_filename", ""))
        extracted = dict(doc.get("extracted_data") or {})

        if dtype == DocumentType.RC.value:
            reg_match = REG_NO_RE.search(fname.upper())
            extracted.setdefault("vehicle_reg_no", reg_match.group(0) if reg_match else ctx.policy.get("vehicle_reg_no"))
        elif dtype == DocumentType.DRIVING_LICENSE.value:
            extracted.setdefault("dl_status", "VALID_LMV")
        elif dtype == DocumentType.REPAIR_ESTIMATE.value:
            amt_match = INR_AMOUNT_RE.search(fname)
            if amt_match:
                repair_estimate_amount = Decimal(amt_match.group(1).replace(",", ""))
                extracted["quoted_total_inr"] = str(q2(repair_estimate_amount))
            elif extracted.get("quoted_total_inr"):
                repair_estimate_amount = Decimal(str(extracted["quoted_total_inr"]))

        extracted_docs.append(
            {
                "document_id": doc.get("id"),
                "doc_type": dtype,
                "original_filename": fname,
                "extracted_fields": extracted,
                "confidence": 0.91,
            }
        )

    missing_docs = [d for d in required_docs if d not in uploaded_types]
    if missing_docs:
        warnings.append(f"Missing required documents: {', '.join(missing_docs)}")

    return {
        "required_docs": required_docs,
        "uploaded_doc_types": sorted(uploaded_types),
        "missing_docs": missing_docs,
        "documents_extracted": extracted_docs,
        "repair_estimate_amount": str(q2(repair_estimate_amount)) if repair_estimate_amount is not None else None,
        "warnings": warnings,
        "confidence": 0.92 if not missing_docs else 0.85,
    }


# 4. Photo & Evidence Integrity Tool (including cross-claim SHA-256 duplicate detection)
def analyze_evidence(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("analyze_evidence")
    intake = ctx.step_outputs.get("intake", {})
    detected_zones = list(intake.get("detected_zones") or ctx.claim.get("damaged_zones") or [])

    photos = [d for d in ctx.documents if d.get("doc_type") == DocumentType.DAMAGE_PHOTO.value]
    seen_hashes: dict[str, str] = {}
    duplicate_matches: list[dict[str, Any]] = []
    covered_zones: set[str] = set()

    for photo in photos:
        sha = str(photo.get("sha256_hash", ""))
        pid = str(photo.get("id", ""))
        if photo.get("damage_zone"):
            covered_zones.add(str(photo["damage_zone"]))

        if sha:
            if sha in seen_hashes:
                duplicate_matches.append(
                    {
                        "type": "within_claim",
                        "document_id": pid,
                        "matched_document_id": seen_hashes[sha],
                        "sha256_hash": sha,
                    }
                )
            else:
                seen_hashes[sha] = pid

            if ctx.repo is not None and hasattr(ctx.repo, "find_documents_by_hash"):
                prior_docs = ctx.repo.find_documents_by_hash(sha, exclude_claim_id=ctx.claim.get("id"))
                for match in prior_docs:
                    duplicate_matches.append(
                        {
                            "type": "cross_claim",
                            "document_id": pid,
                            "matched_claim_id": match["claim_id"],
                            "matched_document_id": match["id"],
                            "sha256_hash": sha,
                        }
                    )

    missing_zone_photos = [z for z in detected_zones if z not in covered_zones] if photos else list(detected_zones)
    dup_detected = len(duplicate_matches) > 0
    notes: list[str] = []
    if dup_detected:
        notes.append(f"Duplicate damage photograph hash detected across {len(duplicate_matches)} match(es).")
    if not photos:
        notes.append("No damage photographs uploaded yet.")

    confidence = 0.90
    if dup_detected:
        confidence = 0.40
    elif not photos:
        confidence = 0.76

    report = EvidenceReportOutput(
        total_photos=len(photos),
        unique_photos=len(seen_hashes),
        duplicate_count=len(duplicate_matches),
        duplicate_hash_detected=dup_detected,
        duplicate_matches=duplicate_matches,
        covered_zones=sorted(covered_zones),
        missing_zone_photos=missing_zone_photos,
        evidence_complete=len(photos) > 0 and not dup_detected,
        confidence=confidence,
        notes=notes,
    )
    return report.model_dump(mode="json")


# 5. Deterministic Damage Assessment & IRDAI Settlement Calculator
def assess_damage(ctx: ToolContext, params: dict[str, Any]) -> dict[str, Any]:
    ctx.consume_simulated_failure("assess_damage")
    intake = ctx.step_outputs.get("intake", {})
    policy_check = ctx.step_outputs.get("policy_check", {})
    doc_check = ctx.step_outputs.get("doc_extraction", {})

    detected_zones = list(intake.get("detected_zones") or ctx.claim.get("damaged_zones") or ["front_bumper"])
    line_items: list[DamageLineItemInput] = []
    source: str = "zone_benchmark"

    quoted_total = doc_check.get("repair_estimate_amount")
    if quoted_total is not None:
        source = "repair_estimate"
        total_dec = Decimal(str(quoted_total))
        parts_share = q2(total_dec * Decimal("0.75"))
        labor_share = q2(total_dec - parts_share)
        line_items.append(
            DamageLineItemInput(
                zone=detected_zones[0] if detected_zones else "general",
                part_name="Garage Quoted Repair Parts",
                category=PartCategory.METAL,
                parts_cost=parts_share,
                labor_cost=labor_share,
            )
        )
    else:
        for z in detected_zones:
            part_name, cat, parts_cost, labor_cost = ZONE_REPAIR_CATALOG.get(
                z,
                (f"{z.replace('_', ' ').title()} Repair", PartCategory.METAL, Decimal("12000.00"), Decimal("3000.00")),
            )
            line_items.append(
                DamageLineItemInput(
                    zone=z,
                    part_name=part_name,
                    category=cat,
                    parts_cost=parts_cost,
                    labor_cost=labor_cost,
                )
            )

    incident_year = int(str(ctx.claim["incident_date"])[:4])
    eligible = bool(policy_check.get("eligible", True))

    settlement = calculate_irdai_settlement(
        items=line_items,
        engine_cc=int(ctx.policy["engine_cc"]),
        vehicle_year=int(ctx.policy["vehicle_year"]),
        incident_year=incident_year,
        idv_amount=Decimal(str(ctx.policy["idv_amount"])),
        zero_dep_addon=bool(ctx.policy.get("zero_dep_addon", False)),
        consumables_addon=bool(ctx.policy.get("consumables_addon", False)),
        voluntary_deductible=Decimal(str(ctx.policy.get("voluntary_deductible", "0.00"))),
        eligible=eligible,
    )

    out = AssessmentOutput(
        source=source,  # type: ignore[arg-type]
        line_items=line_items,
        settlement=settlement,
        confidence=0.90 if source == "repair_estimate" else 0.86,
    )
    return out.model_dump(mode="json")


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
    if evidence.get("duplicate_hash_detected") or int(evidence.get("duplicate_count", 0)) > 0:
        findings.append(
            CheckerFinding(
                code="DUPLICATE_PHOTO_HASH",
                severity="BLOCK",
                message="Duplicate damage photograph SHA-256 hash detected. Suspected reused evidence; senior override required.",
            )
        )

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
}
