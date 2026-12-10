"""Typed domain and application exceptions mapped cleanly to HTTP errors."""

from __future__ import annotations


class ClaimPilotError(Exception):
    status_code: int = 400
    error_code: str = "CLAIMPILOT_ERROR"

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class AuthenticationError(ClaimPilotError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"


class AuthorizationError(ClaimPilotError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(ClaimPilotError):
    status_code = 404
    error_code = "NOT_FOUND"


class ValidationError(ClaimPilotError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class ConflictError(ClaimPilotError):
    status_code = 409
    error_code = "CONFLICT"


class PayloadTooLargeError(ClaimPilotError):
    status_code = 413
    error_code = "PAYLOAD_TOO_LARGE"


class SecurityViolationError(ClaimPilotError):
    status_code = 400
    error_code = "SECURITY_VIOLATION"


class WorkflowValidationError(ClaimPilotError):
    status_code = 422
    error_code = "WORKFLOW_VALIDATION_ERROR"


class TransientToolError(ClaimPilotError):
    status_code = 503
    error_code = "TRANSIENT_TOOL_ERROR"


class PermanentToolError(ClaimPilotError):
    status_code = 500
    error_code = "PERMANENT_TOOL_ERROR"


class HumanApprovalRequiredError(ClaimPilotError):
    status_code = 409
    error_code = "HUMAN_APPROVAL_REQUIRED"
