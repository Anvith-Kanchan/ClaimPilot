"""Pydantic v2 structured schemas for requests, agent outputs, workflows, and responses."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from claimpilot.domain.enums import (
    CheckerVerdict,
    ClaimStatus,
    DocumentType,
    Language,
    PartCategory,
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# --- Auth & Users ---
class LoginRequest(StrictModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=6, max_length=128)


class RegisterRequest(StrictModel):
    email: str = Field(min_length=3, max_length=200)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    preferred_language: Language = Language.EN


# --- Claims ---
class CreateClaimRequest(StrictModel):
    policy_id: str = Field(min_length=3)
    incident_date: str = Field(description="ISO date YYYY-MM-DD")
    incident_location: str = Field(min_length=2, max_length=240)
    incident_description: str = Field(min_length=10, max_length=4000)
    damaged_zones: list[str] = Field(default_factory=list)
    third_party_involved: bool = False
    drivable: bool = True
    language: Language = Language.EN
    simulate_failures: dict[str, int] | None = Field(
        default=None,
        description="Optional test/demo hook: map of step_id or tool_name -> failure count to inject",
    )


class ChatMessageRequest(StrictModel):
    message: str = Field(min_length=1, max_length=2000)
    language: Language | None = None


class AssignHandlerRequest(StrictModel):
    handler_id: str = Field(min_length=3)


class ClaimDecisionRequest(StrictModel):
    decision: Literal["APPROVE", "REJECT"]
    reason: str = Field(min_length=5, max_length=1000)
    override_checker_block: bool = False

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Decision reason must contain at least 5 non-whitespace characters.")
        return cleaned


class RetryWorkflowRequest(StrictModel):
    resume_from_failed: bool = True
    clear_simulated_failures: bool = True


# --- Agent & Financial Structured Outputs ---
class IntakeAgentOutput(BaseModel):
    incident_type: str
    severity: Literal["minor", "moderate", "severe", "total_loss"]
    detected_zones: list[str]
    third_party_involved: bool
    police_report_needed: bool
    extracted_keywords: list[str]
    follow_up_questions: list[str]
    language: Language
    confidence: float = Field(ge=0.0, le=1.0)
    assistant_reply: str
    injection_flagged: bool = False
    matched_injection_rules: list[str] = Field(default_factory=list)


class DocumentExtractionOutput(BaseModel):
    doc_type: DocumentType
    extracted_fields: dict[str, Any]
    confidence: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class PolicyVerificationOutput(BaseModel):
    eligible: bool
    reasons: list[str] = Field(default_factory=list)
    policy_number: str = ""
    coverage_type: str = ""
    idv_amount: Decimal = Decimal("0.00")
    zero_dep_addon: bool = False
    consumables_addon: bool = False
    compulsory_deductible: Decimal = Decimal("0.00")
    voluntary_deductible: Decimal = Decimal("0.00")
    vehicle_age_years: float = 0.0
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class EvidenceReportOutput(BaseModel):
    total_photos: int
    unique_photos: int
    duplicate_count: int
    duplicate_hash_detected: bool
    duplicate_matches: list[dict[str, Any]] = Field(default_factory=list)
    covered_zones: list[str]
    missing_zone_photos: list[str]
    evidence_complete: bool
    confidence: float = Field(ge=0.0, le=1.0)
    notes: list[str] = Field(default_factory=list)
    near_duplicate_photo_detected: bool = False
    near_duplicate_count: int = 0
    near_duplicate_matches: list[dict[str, Any]] = Field(default_factory=list)
    vision_detected_zones: list[str] = Field(default_factory=list)
    claim_zone_discrepancies: list[str] = Field(default_factory=list)
    low_quality_document_ids: list[str] = Field(default_factory=list)


class DamageLineItemInput(BaseModel):
    zone: str = "general"
    part_name: str
    category: PartCategory
    parts_cost: Decimal = Field(ge=Decimal("0"))
    labor_cost: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class SettlementBreakdown(BaseModel):
    gross_parts_total: Decimal
    depreciation_total: Decimal
    covered_parts_total: Decimal
    labor_total: Decimal
    gst_total: Decimal
    compulsory_deductible: Decimal
    voluntary_deductible: Decimal
    idv_limit: Decimal
    idv_capped: bool
    constructive_total_loss: bool
    net_payable_estimate: Decimal
    customer_out_of_pocket: Decimal
    line_item_breakdown: list[dict[str, Any]] = Field(default_factory=list)
    formula_notes: list[str] = Field(default_factory=list)


class AssessmentOutput(BaseModel):
    source: Literal["repair_estimate", "zone_benchmark"]
    line_items: list[DamageLineItemInput]
    settlement: SettlementBreakdown
    confidence: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class RoutingOutput(BaseModel):
    next_status: ClaimStatus
    route: str
    reasons: list[str]
    requires_human_review: bool
    priority: Literal["LOW", "NORMAL", "HIGH", "CRITICAL"]


class CheckerFinding(BaseModel):
    code: str
    severity: Literal["INFO", "WARNING", "BLOCK"]
    message: str


class CheckerReportOutput(BaseModel):
    verdict: CheckerVerdict
    summary: str
    overall_confidence: float = Field(ge=0.0, le=1.0)
    findings: list[CheckerFinding] = Field(default_factory=list)
    math_verified: bool
    human_review_mandatory: bool


# --- Workflow Builder DAG Schemas ---
class RetryPolicy(BaseModel):
    max_attempts: int = Field(default=3, ge=1, le=5)
    backoff_multiplier: float = Field(default=2.0, ge=1.0, le=5.0)


class WorkflowCondition(StrictModel):
    """Recursive condition AST; legacy flat leaf conditions remain compatible."""

    field: str | None = Field(default=None, min_length=1, max_length=160)
    operator: Literal[
        ">", ">=", "<", "<=", "==", "!=", "in", "not_in",
        "contains", "regex", "exists", "not_exists",
    ] | None = None
    value: Any = None
    all: list["WorkflowCondition"] | None = Field(default=None, min_length=1, max_length=25)
    any: list["WorkflowCondition"] | None = Field(default=None, min_length=1, max_length=25)
    not_condition: "WorkflowCondition | None" = Field(default=None, alias="not")

    @model_validator(mode="after")
    def validate_condition_shape(self):
        combinators = sum(item is not None for item in (self.all, self.any, self.not_condition))
        has_leaf = self.field is not None or self.operator is not None
        if combinators:
            if combinators != 1 or has_leaf:
                raise ValueError("A compound condition must contain exactly one of all, any, or not.")
        elif self.field is None or self.operator is None:
            raise ValueError("A leaf condition requires both field and operator.")
        return self


WorkflowCondition.model_rebuild()


class WorkflowStepSpec(StrictModel):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")
    name: str = Field(min_length=1, max_length=120)
    tool: str = Field(min_length=2, max_length=64)
    depends_on: list[str] = Field(default_factory=list, max_length=25)
    parallel_group: str | None = None
    condition: WorkflowCondition | None = None
    branch_mode: Literal["ALL_DEPS_SUCCEED", "ANY_DEP_SUCCEEDS"] = "ALL_DEPS_SUCCEED"
    ui_position: dict[str, float] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    on_failure: Literal["FAIL_WORKFLOW", "ROUTE_MANUAL_REVIEW", "CONTINUE"] = "FAIL_WORKFLOW"


class WorkflowSpec(BaseModel):
    trigger: Literal["motor_accident_claim_submitted", "claim_updated", "manual"] = (
        "motor_accident_claim_submitted"
    )
    manual_review_threshold_inr: Decimal = Field(default=Decimal("50000"), ge=Decimal("0"))
    steps: list[WorkflowStepSpec] = Field(min_length=1, max_length=25)


class CompileWorkflowRequest(StrictModel):
    name: str = Field(min_length=3, max_length=100)
    description_nl: str = Field(min_length=15, max_length=3000)
    activate: bool = True


class ActivateWorkflowRequest(StrictModel):
    workflow_id: str = Field(min_length=3)


class GenerateWorkflowRequest(StrictModel):
    description_nl: str = Field(min_length=15, max_length=5000)


class SaveWorkflowRequest(StrictModel):
    name: str = Field(min_length=3, max_length=100)
    description_nl: str = Field(default="Saved from visual workflow editor", max_length=5000)
    spec: dict[str, Any]
    activate: bool = False


class WorkflowSimulationRequest(StrictModel):
    spec: dict[str, Any]
    sample_context: dict[str, Any] = Field(default_factory=dict)
