"""Domain enumerations for ClaimPilot."""

from __future__ import annotations

from enum import Enum


class UserRole(str, Enum):
    CUSTOMER = "CUSTOMER"
    HANDLER = "HANDLER"
    ADMIN = "ADMIN"


class Language(str, Enum):
    EN = "en"
    HI = "hi"


class CoverageType(str, Enum):
    COMPREHENSIVE = "COMPREHENSIVE"
    THIRD_PARTY_ONLY = "THIRD_PARTY_ONLY"


class PolicyStatus(str, Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class ClaimStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    PROCESSING = "PROCESSING"
    DOCS_REQUIRED = "DOCS_REQUIRED"
    AWAITING_REVIEW = "AWAITING_REVIEW"
    HIGH_VALUE_REVIEW = "HIGH_VALUE_REVIEW"
    INELIGIBLE = "INELIGIBLE"
    FAILED = "FAILED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class DocumentType(str, Enum):
    DAMAGE_PHOTO = "DAMAGE_PHOTO"
    RC = "RC"
    DRIVING_LICENSE = "DRIVING_LICENSE"
    FIR = "FIR"
    REPAIR_ESTIMATE = "REPAIR_ESTIMATE"
    POLICY_COPY = "POLICY_COPY"


class DocumentValidationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    FLAGGED = "FLAGGED"
    REJECTED = "REJECTED"


class WorkflowRunStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PAUSED = "PAUSED"


class StepStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


StepRunStatus = StepStatus


class PartCategory(str, Enum):
    PLASTIC_RUBBER = "PLASTIC_RUBBER"
    FIBERGLASS = "FIBERGLASS"
    GLASS = "GLASS"
    METAL = "METAL"
    CONSUMABLE = "CONSUMABLE"


class PartMaterial(str, Enum):
    RUBBER = "rubber"
    PLASTIC = "plastic"
    NYLON = "nylon"
    GLASS = "glass"
    FIBERGLASS = "fiberglass"
    METAL = "metal"
    LABOR = "labor"
    CONSUMABLES = "consumables"


class CheckerVerdict(str, Enum):
    PASS = "PASS"
    FLAG = "FLAG"
    BLOCK = "BLOCK"
