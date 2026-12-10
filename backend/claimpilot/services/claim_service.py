"""Core application service coordinating auth, claims, documents, workflows, and human decisions."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from typing import Any

from claimpilot.agents.bilingual import chat_followup_reply, detect_language, notification_message
from claimpilot.config import Settings
from claimpilot.domain.enums import (
    CheckerVerdict,
    ClaimStatus,
    DocumentType,
    Language,
    UserRole,
    WorkflowRunStatus,
)
from claimpilot.domain.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    HumanApprovalRequiredError,
    NotFoundError,
    ValidationError,
)
from claimpilot.domain.schemas import (
    ActivateWorkflowRequest,
    AssignHandlerRequest,
    ChatMessageRequest,
    ClaimDecisionRequest,
    CompileWorkflowRequest,
    CreateClaimRequest,
    LoginRequest,
    RegisterRequest,
    RetryWorkflowRequest,
    GenerateWorkflowRequest,
    SaveWorkflowRequest,
    WorkflowSimulationRequest,
    WorkflowSpec,
)
from claimpilot.infrastructure.repository import ClaimPilotRepository
from claimpilot.infrastructure.storage import LocalObjectStorage
from claimpilot.infrastructure.telemetry import MetricsRegistry, utc_now_iso
from claimpilot.security.auth import (
    AuthContext,
    create_access_token,
    hash_password,
    require_roles,
    verify_password,
)
from claimpilot.security.sanitizer import inspect_and_sanitize_text, validate_uploaded_file
from claimpilot.workflows.compiler import (
    compile_natural_language_workflow,
    enforce_workflow_safety_invariants,
    validate_workflow_spec,
    workflow_tool_catalog,
)
from claimpilot.workflows.engine import WorkflowEngine


def _request_hash(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class ClaimPilotService:
    def __init__(
        self,
        *,
        repo: ClaimPilotRepository,
        storage: LocalObjectStorage,
        engine: WorkflowEngine,
        settings: Settings,
        metrics: MetricsRegistry,
        queue: Any | None = None,
    ) -> None:
        self.repo = repo
        self.storage = storage
        self.engine = engine
        self.settings = settings
        self.metrics = metrics
        if queue is None:
            from claimpilot.infrastructure.queue import SyncInProcessQueue
            queue = SyncInProcessQueue()
        self.queue = queue
        self.async_execution = bool(settings.redis_url) or settings.execution_mode == "async"
        if self.async_execution and not settings.redis_url:
            raise RuntimeError("CLAIMPILOT_EXECUTION_MODE=async requires CLAIMPILOT_REDIS_URL.")

    def _enqueue_workflow_job(
        self,
        *,
        claim: dict[str, Any],
        policy: dict[str, Any],
        workflow_row: dict[str, Any],
        trace_id: str,
        resume_from_run_id: str | None = None,
        simulate_failures: dict[str, int] | None = None,
        actor_id: str | None = None,
        actor_role: str = "SYSTEM",
    ) -> dict[str, Any]:
        payload = {
            "claim_id": claim["id"],
            "policy_id": policy["id"],
            "workflow_id": workflow_row["id"],
            "workflow_version": workflow_row["version"],
            "resume_from_run_id": resume_from_run_id,
            "simulate_failures": simulate_failures,
        }
        with self.repo.db.transaction():
            run = self.repo.create_workflow_run(
                claim_id=claim["id"],
                workflow_id=workflow_row["id"],
                workflow_version=workflow_row["version"],
                trace_id=trace_id,
                status="PENDING",
            )
            job = self.repo.create_workflow_job(
                claim_id=claim["id"],
                run_id=run["id"],
                workflow_id=workflow_row["id"],
                trace_id=trace_id,
                payload=payload,
            )
            self.repo.append_audit(
                claim_id=claim["id"],
                actor_id=actor_id,
                actor_role=actor_role,
                event_type="WORKFLOW_JOB_QUEUED",
                payload={"job_id": job["id"], "run_id": run["id"], "workflow_version": workflow_row["version"]},
                trace_id=trace_id,
            )
        self.queue.enqueue(job["id"], payload)
        self.metrics.inc("workflow_jobs.enqueued")
        return job

    # --- Auth ---
    def _sanitize_user(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "phone": row["phone"],
            "role": row["role"],
            "preferred_language": row["preferred_language"],
            "created_at": row["created_at"],
        }

    def register(self, req: RegisterRequest, trace_id: str) -> dict[str, Any]:
        existing = self.repo.get_user_by_email(req.email)
        if existing:
            raise ConflictError("An account with this email already exists.")
        user = self.repo.create_user(
            email=req.email,
            full_name=req.full_name,
            phone=req.phone,
            password_hash=hash_password(req.password),
            role=UserRole.CUSTOMER.value,
            preferred_language=req.preferred_language.value,
        )
        token = create_access_token(
            user_id=user["id"],
            email=user["email"],
            role=user["role"],
            full_name=user["full_name"],
            preferred_language=user["preferred_language"],
            secret=self.settings.jwt_secret,
            expiry_minutes=self.settings.jwt_expiry_minutes,
        )
        self.repo.append_audit(
            claim_id=None,
            actor_id=user["id"],
            actor_role=user["role"],
            event_type="USER_REGISTERED",
            payload={"email": user["email"]},
            trace_id=trace_id,
        )
        return {"access_token": token, "token_type": "bearer", "user": self._sanitize_user(user)}

    def login(self, req: LoginRequest, trace_id: str) -> dict[str, Any]:
        user = self.repo.get_user_by_email(req.email)
        if not user or not verify_password(req.password, user["password_hash"]):
            raise AuthenticationError("Invalid email or password.")
        if not user.get("is_active", 1):
            raise AuthenticationError("User account is disabled.")
        token = create_access_token(
            user_id=user["id"],
            email=user["email"],
            role=user["role"],
            full_name=user["full_name"],
            preferred_language=user["preferred_language"],
            secret=self.settings.jwt_secret,
            expiry_minutes=self.settings.jwt_expiry_minutes,
        )
        self.metrics.inc("auth.login.succeeded")
        return {"access_token": token, "token_type": "bearer", "user": self._sanitize_user(user)}

    # --- Policies ---
    def list_policies(self, auth: AuthContext) -> list[dict[str, Any]]:
        if auth.role == UserRole.CUSTOMER:
            return self.repo.list_policies_for_user(auth.user_id)
        return self.repo.list_all_policies()

    # --- Internal Helpers ---
    def _assert_claim_access(self, auth: AuthContext, claim: dict[str, Any]) -> None:
        if auth.role == UserRole.CUSTOMER and claim["customer_id"] != auth.user_id:
            raise AuthorizationError("Customers may only access their own claims.")

    def _apply_workflow_run_to_claim(
        self,
        *,
        claim: dict[str, Any],
        run: dict[str, Any],
        trace_id: str,
        emit_intake_message: bool = False,
    ) -> dict[str, Any]:
        ctx = run.get("context") or {}
        if run["status"] == WorkflowRunStatus.FAILED.value:
            updated = self.repo.update_claim(
                claim["id"],
                {
                    "status": ClaimStatus.FAILED.value,
                    "intake_summary": ctx.get("intake") or claim.get("intake_summary"),
                },
            )
            self.repo.append_audit(
                claim_id=claim["id"],
                actor_id=None,
                actor_role="SYSTEM",
                event_type="WORKFLOW_RUN_FAILED",
                payload={"run_id": run["id"], "error": run.get("error_message")},
                trace_id=trace_id,
            )
            return updated

        intake = ctx.get("intake") or {}
        doc_ext = ctx.get("doc_extraction") or {}
        assessment = ctx.get("assessment") or {}
        routing = ctx.get("routing") or {}
        checker = ctx.get("checker") or {}

        settlement = assessment.get("settlement") or {}
        net_est = settlement.get("net_payable_estimate")
        next_status = routing.get("next_status", ClaimStatus.AWAITING_REVIEW.value)
        detected_lang = intake.get("language") or claim.get("language", "en")

        updates: dict[str, Any] = {
            "status": next_status,
            "language": detected_lang,
            "incident_type": intake.get("incident_type", claim.get("incident_type", "collision")),
            "damaged_zones": intake.get("detected_zones", claim.get("damaged_zones", [])),
            "third_party_involved": intake.get("third_party_involved", claim.get("third_party_involved", False)),
            "required_docs": doc_ext.get("required_docs") or intake.get("required_docs", []),
            "missing_docs": doc_ext.get("missing_docs") if "missing_docs" in doc_ext else intake.get("missing_docs", []),
            "follow_up_questions": intake.get("follow_up_questions", []),
            "intake_summary": intake or None,
            "assessment": assessment or None,
            "settlement_breakdown": settlement or None,
            "checker_report": checker or None,
            "estimated_settlement": str(net_est) if net_est is not None else None,
        }
        updated = self.repo.update_claim(claim["id"], updates)

        if emit_intake_message and intake.get("assistant_reply"):
            self.repo.add_message(
                claim_id=claim["id"],
                sender_role="AGENT",
                language=detected_lang,
                content=intake["assistant_reply"],
                metadata={"step": "intake", "run_id": run["id"]},
            )

        self.repo.append_audit(
            claim_id=claim["id"],
            actor_id=None,
            actor_role="SYSTEM",
            event_type="WORKFLOW_RUN_COMPLETED",
            payload={
                "run_id": run["id"],
                "status": next_status,
                "estimated_settlement": str(net_est) if net_est is not None else None,
                "checker_verdict": checker.get("verdict"),
            },
            trace_id=trace_id,
        )
        return updated

    def _build_claim_bundle(self, claim_id: str) -> dict[str, Any]:
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        policy = self.repo.get_policy(claim["policy_id"])
        return {
            "claim": claim,
            "policy": policy,
            "messages": self.repo.list_messages(claim_id),
            "documents": [
                {key: value for key, value in document.items() if key != "storage_key"}
                for document in self.repo.list_documents(claim_id)
            ],
            "audit_events": self.repo.list_audit_events(claim_id),
            "notifications": self.repo.list_notifications(claim_id=claim_id),
        }

    # --- Claims Lifecycle ---
    def create_claim(
        self,
        auth: AuthContext,
        req: CreateClaimRequest,
        *,
        trace_id: str,
        idempotency_key: str | None = None,
        request_path: str = "/api/v1/claims",
        force_sync: bool = False,
    ) -> tuple[int, dict[str, Any]]:
        payload_dict = req.model_dump(mode="json")
        req_hash = _request_hash(payload_dict)

        if idempotency_key:
            cached = self.repo.get_idempotency_record(idempotency_key, auth.user_id, request_path)
            if cached:
                if cached["request_hash"] != req_hash:
                    raise ConflictError(
                        "Idempotency-Key was already used with a different request payload."
                    )
                return int(cached["status_code"]), cached["response"]

        # Validate ISO date strictly
        try:
            date.fromisoformat(req.incident_date)
        except ValueError as exc:
            raise ValidationError("incident_date must be a valid ISO date YYYY-MM-DD.") from exc

        policy = self.repo.get_policy(req.policy_id)
        if not policy:
            raise NotFoundError(f"Policy '{req.policy_id}' not found.")
        if auth.role == UserRole.CUSTOMER and policy["user_id"] != auth.user_id:
            raise AuthorizationError("You may only file a claim against your own policy.")

        wf = self.repo.get_active_workflow()
        if not wf:
            raise NotFoundError("No active claim workflow is configured.")

        detected_lang = detect_language(req.incident_description, fallback=req.language)
        claim = self.repo.create_claim(
            {
                "policy_id": policy["id"],
                "customer_id": policy["user_id"],
                "language": detected_lang.value,
                "status": ClaimStatus.PROCESSING.value,
                "incident_date": req.incident_date,
                "incident_location": req.incident_location,
                "incident_description": req.incident_description,
                "damaged_zones": req.damaged_zones,
                "third_party_involved": req.third_party_involved,
                "drivable": req.drivable,
                "workflow_id": wf["id"],
                "workflow_version": wf["version"],
            }
        )

        self.repo.add_message(
            claim_id=claim["id"],
            sender_role="CUSTOMER",
            language=detected_lang.value,
            content=req.incident_description,
            metadata={"type": "fnol_initial"},
        )
        self.repo.append_audit(
            claim_id=claim["id"],
            actor_id=auth.user_id,
            actor_role=auth.role.value,
            event_type="CLAIM_SUBMITTED",
            payload={
                "policy_id": policy["id"],
                "workflow_id": wf["id"],
                "workflow_version": wf["version"],
            },
            trace_id=trace_id,
        )

        if self.async_execution and not force_sync:
            job = self._enqueue_workflow_job(
                claim=claim, policy=policy, workflow_row=wf, trace_id=trace_id,
                simulate_failures=req.simulate_failures, actor_id=auth.user_id, actor_role=auth.role.value,
            )
            bundle = {**self._build_claim_bundle(claim["id"]), "job": job, "run_status": "QUEUED"}
            status_code = 202
        else:
            run = self.engine.execute_run(
                claim=claim,
                policy=policy,
                documents=[],
                workflow_row=wf,
                trace_id=trace_id,
                simulate_failures=req.simulate_failures,
            )
            self._apply_workflow_run_to_claim(
                claim=claim, run=run, trace_id=trace_id, emit_intake_message=True
            )
            bundle = self._build_claim_bundle(claim["id"])
            status_code = 201
        self.metrics.inc("claims.created")
        if idempotency_key:
            self.repo.save_idempotency_record(
                key=idempotency_key,
                user_id=auth.user_id,
                request_path=request_path,
                request_hash=req_hash,
                status_code=status_code,
                response=bundle,
            )
        return status_code, bundle

    def list_claims(self, auth: AuthContext, *, status: str | None = None) -> list[dict[str, Any]]:
        if auth.role == UserRole.CUSTOMER:
            return self.repo.list_claims(customer_id=auth.user_id, status=status)
        return self.repo.list_claims(status=status)

    def get_claim_detail(self, auth: AuthContext, claim_id: str) -> dict[str, Any]:
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        self._assert_claim_access(auth, claim)
        return self._build_claim_bundle(claim_id)

    def get_claim_document(
        self,
        auth: AuthContext,
        claim_id: str,
        doc_id: str,
    ) -> tuple[dict[str, Any], bytes]:
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        self._assert_claim_access(auth, claim)

        document = self.repo.get_document(doc_id)
        if not document or document["claim_id"] != claim_id:
            raise NotFoundError(f"Document '{doc_id}' not found for this claim.")
        if not self.storage.exists(document["storage_key"]):
            raise NotFoundError("The uploaded document file is no longer available.")
        try:
            content = self.storage.get_bytes(document["storage_key"])
        except FileNotFoundError as exc:
            raise NotFoundError("The uploaded document file is no longer available.") from exc
        return document, content

    def post_chat_message(
        self,
        auth: AuthContext,
        claim_id: str,
        req: ChatMessageRequest,
        *,
        trace_id: str,
    ) -> dict[str, Any]:
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        self._assert_claim_access(auth, claim)

        san = inspect_and_sanitize_text(req.message)
        fallback_lang = req.language or Language(claim.get("language", "en"))
        lang = detect_language(san.cleaned_text, fallback=fallback_lang)

        sender_role = "CUSTOMER" if auth.role == UserRole.CUSTOMER else "HANDLER"
        user_msg = self.repo.add_message(
            claim_id=claim_id,
            sender_role=sender_role,
            language=lang.value,
            content=san.cleaned_text,
            metadata={"injection_flagged": san.flagged, "matched_rules": san.matched_rules},
        )

        if san.flagged:
            self.repo.append_audit(
                claim_id=claim_id,
                actor_id=auth.user_id,
                actor_role=auth.role.value,
                event_type="PROMPT_INJECTION_DETECTED_IN_CHAT",
                payload={"matched_rules": san.matched_rules},
                trace_id=trace_id,
            )
            self.metrics.inc("security.prompt_injection_flagged")

        reply_text = chat_followup_reply(
            lang,
            message=san.cleaned_text,
            claim_number=claim["claim_number"],
            status=claim["status"],
            missing_docs=claim.get("missing_docs") or [],
            estimated_settlement=claim.get("estimated_settlement"),
            injection_flagged=san.flagged,
        )
        agent_msg = self.repo.add_message(
            claim_id=claim_id,
            sender_role="AGENT",
            language=lang.value,
            content=reply_text,
            metadata={"injection_flagged": san.flagged},
        )
        return {
            "user_message": user_msg,
            "agent_reply": agent_msg,
            "injection_flagged": san.flagged,
        }

    def upload_document(
        self,
        auth: AuthContext,
        claim_id: str,
        *,
        doc_type_raw: str,
        filename: str,
        content: bytes,
        declared_mime: str | None,
        damage_zone: str | None,
        trace_id: str,
        force_sync: bool = False,
    ) -> dict[str, Any]:
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        self._assert_claim_access(auth, claim)

        try:
            doc_type = DocumentType(doc_type_raw)
        except ValueError as exc:
            raise ValidationError(
                f"Invalid doc_type '{doc_type_raw}'.",
                details={"allowed": [d.value for d in DocumentType]},
            ) from exc

        validated = validate_uploaded_file(
            filename=filename,
            content=content,
            max_bytes=self.settings.max_upload_bytes,
            declared_mime=declared_mime,
        )
        storage_key = self.storage.put_bytes(claim_id, validated.safe_filename, content)

        doc = self.repo.add_document(
            {
                "claim_id": claim_id,
                "doc_type": doc_type.value,
                "original_filename": validated.safe_filename,
                "storage_key": storage_key,
                "mime_type": validated.mime_type,
                "size_bytes": validated.size_bytes,
                "sha256_hash": validated.sha256_hash,
                "damage_zone": damage_zone or None,
                "uploaded_by": auth.user_id,
            }
        )
        self.repo.append_audit(
            claim_id=claim_id,
            actor_id=auth.user_id,
            actor_role=auth.role.value,
            event_type="DOCUMENT_UPLOADED",
            payload={
                "doc_id": doc["id"],
                "doc_type": doc_type.value,
                "filename": validated.safe_filename,
                "sha256_hash": validated.sha256_hash,
            },
            trace_id=trace_id,
        )

        # Re-run workflow with updated documents unless claim is already finalized
        queued_job = None
        if claim["status"] not in (ClaimStatus.APPROVED.value, ClaimStatus.REJECTED.value):
            policy = self.repo.get_policy(claim["policy_id"])
            wf = self.repo.get_workflow(claim["workflow_id"]) if claim.get("workflow_id") else self.repo.get_active_workflow()
            assert policy is not None and wf is not None
            if self.async_execution and not force_sync:
                queued_job = self._enqueue_workflow_job(
                    claim=claim, policy=policy, workflow_row=wf, trace_id=trace_id,
                    actor_id=auth.user_id, actor_role=auth.role.value,
                )
            else:
                docs = self.repo.list_documents(claim_id)
                run = self.engine.execute_run(
                    claim=claim,
                    policy=policy,
                    documents=docs,
                    workflow_row=wf,
                    trace_id=trace_id,
                )
                self._apply_workflow_run_to_claim(claim=claim, run=run, trace_id=trace_id)

        self.metrics.inc("documents.uploaded")
        refreshed_doc = self.repo.get_document(doc["id"])
        if refreshed_doc is None:
            raise NotFoundError("Uploaded document could not be loaded after persistence.")
        safe_document = {key: value for key, value in refreshed_doc.items() if key != "storage_key"}
        result = {"document": safe_document, **self._build_claim_bundle(claim_id)}
        if queued_job:
            result.update({"job": queued_job, "run_status": "QUEUED"})
        return result

    def retry_claim_workflow(
        self,
        auth: AuthContext,
        claim_id: str,
        req: RetryWorkflowRequest,
        *,
        trace_id: str,
        force_sync: bool = False,
    ) -> dict[str, Any]:
        require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        if claim["status"] in (ClaimStatus.APPROVED.value, ClaimStatus.REJECTED.value):
            raise ConflictError("Cannot retry workflow on a claim that is already finalized.")

        policy = self.repo.get_policy(claim["policy_id"])
        wf = self.repo.get_workflow(claim["workflow_id"]) if claim.get("workflow_id") else self.repo.get_active_workflow()
        assert policy is not None and wf is not None

        prev_run = self.repo.get_latest_workflow_run(claim_id)
        resume_id = prev_run["id"] if (req.resume_from_failed and prev_run) else None

        self.repo.append_audit(
            claim_id=claim_id,
            actor_id=auth.user_id,
            actor_role=auth.role.value,
            event_type="WORKFLOW_RETRY_TRIGGERED",
            payload={"resume_from_run_id": resume_id},
            trace_id=trace_id,
        )

        if self.async_execution and not force_sync:
            job = self._enqueue_workflow_job(
                claim=claim, policy=policy, workflow_row=wf, trace_id=trace_id,
                resume_from_run_id=resume_id,
                simulate_failures={} if req.clear_simulated_failures else None,
                actor_id=auth.user_id, actor_role=auth.role.value,
            )
            return {**self._build_claim_bundle(claim_id), "job": job, "run_status": "QUEUED"}

        run = self.engine.execute_run(
            claim=claim,
            policy=policy,
            documents=self.repo.list_documents(claim_id),
            workflow_row=wf,
            trace_id=trace_id,
            simulate_failures={} if req.clear_simulated_failures else None,
            resume_from_run_id=resume_id,
        )
        self._apply_workflow_run_to_claim(claim=claim, run=run, trace_id=trace_id)
        return self._build_claim_bundle(claim_id)

    def assign_handler(
        self,
        auth: AuthContext,
        claim_id: str,
        req: AssignHandlerRequest,
        *,
        trace_id: str,
    ) -> dict[str, Any]:
        require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        handler = self.repo.get_user_by_id(req.handler_id)
        if not handler or handler["role"] not in (UserRole.HANDLER.value, UserRole.ADMIN.value):
            raise ValidationError("Assigned user must be a valid HANDLER or ADMIN.")
        updated = self.repo.update_claim(claim_id, {"assigned_handler_id": handler["id"]})
        self.repo.append_audit(
            claim_id=claim_id,
            actor_id=auth.user_id,
            actor_role=auth.role.value,
            event_type="HANDLER_ASSIGNED",
            payload={"assigned_handler_id": handler["id"], "handler_name": handler["full_name"]},
            trace_id=trace_id,
        )
        return {"claim": updated}

    def decide_claim(
        self,
        auth: AuthContext,
        claim_id: str,
        req: ClaimDecisionRequest,
        *,
        trace_id: str,
    ) -> dict[str, Any]:
        require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        if claim["status"] in (ClaimStatus.APPROVED.value, ClaimStatus.REJECTED.value):
            raise ConflictError(f"Claim is already finalized with status '{claim['status']}'.")
        if claim["status"] == ClaimStatus.FAILED.value:
            raise ConflictError("Cannot decide a FAILED claim before retrying its workflow.")

        checker = claim.get("checker_report") or {}
        verdict = checker.get("verdict")
        est_amount = Decimal(str(claim.get("estimated_settlement") or "0.00"))

        if req.decision == "APPROVE":
            if verdict == CheckerVerdict.BLOCK.value:
                if auth.role != UserRole.ADMIN or not req.override_checker_block:
                    if auth.role == UserRole.HANDLER:
                        self.repo.append_audit(
                            claim_id=claim_id,
                            actor_id=auth.user_id,
                            actor_role=auth.role.value,
                            event_type="CLAIM_DECISION_ESCALATED",
                            payload={
                                "decision": req.decision,
                                "reason": req.reason,
                                "required_role": UserRole.ADMIN.value,
                                "checker_verdict": verdict,
                            },
                            trace_id=trace_id,
                        )
                    raise HumanApprovalRequiredError(
                        "Checker verdict is BLOCK. Only an ADMIN with override_checker_block=true may approve.",
                        details={"checker_verdict": verdict, "findings": checker.get("findings", [])},
                    )
            if auth.role == UserRole.HANDLER and est_amount > self.settings.handler_approval_limit_inr:
                self.repo.append_audit(
                    claim_id=claim_id,
                    actor_id=auth.user_id,
                    actor_role=auth.role.value,
                    event_type="CLAIM_DECISION_ESCALATED",
                    payload={
                        "decision": req.decision,
                        "reason": req.reason,
                        "required_role": UserRole.ADMIN.value,
                        "estimated_settlement": str(est_amount),
                        "handler_limit": str(self.settings.handler_approval_limit_inr),
                    },
                    trace_id=trace_id,
                )
                raise HumanApprovalRequiredError(
                    f"Estimated settlement INR {est_amount} exceeds handler approval authority "
                    f"(INR {self.settings.handler_approval_limit_inr}). Senior ADMIN approval required.",
                    details={
                        "estimated_settlement": str(est_amount),
                        "handler_limit": str(self.settings.handler_approval_limit_inr),
                    },
                )
            new_status = ClaimStatus.APPROVED.value
        else:
            new_status = ClaimStatus.REJECTED.value

        self.repo.update_claim(
            claim_id,
            {
                "status": new_status,
                "decision_reason": req.reason,
                "decided_by": auth.user_id,
                "decided_at": utc_now_iso(),
            },
        )
        self.repo.append_audit(
            claim_id=claim_id,
            actor_id=auth.user_id,
            actor_role=auth.role.value,
            event_type=f"CLAIM_{new_status}",
            payload={
                "decision": req.decision,
                "reason": req.reason,
                "override_checker_block": req.override_checker_block,
                "estimated_settlement": str(est_amount),
            },
            trace_id=trace_id,
        )

        lang = Language(claim.get("language", "en"))
        title, body = notification_message(
            lang,
            claim_number=claim["claim_number"],
            status=new_status,
            estimated_settlement=str(est_amount),
            missing_docs=[],
        )
        self.repo.add_notification(
            claim_id=claim_id,
            user_id=claim["customer_id"],
            language=lang.value,
            title=title,
            body=f"{body} Reason: {req.reason}",
        )
        self.metrics.inc(f"claims.decided.{new_status.lower()}")
        return self._build_claim_bundle(claim_id)

    # --- Admin No-Code Workflow Builder ---
    def list_workflows(self, auth: AuthContext) -> list[dict[str, Any]]:
        require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
        return self.repo.list_workflows()

    def compile_workflow(
        self,
        auth: AuthContext,
        req: CompileWorkflowRequest,
        *,
        trace_id: str,
    ) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        spec = compile_natural_language_workflow(
            req.description_nl,
            default_threshold=self.settings.manual_review_threshold_inr,
            settings=self.settings,
        )
        validate_workflow_spec(spec, enforce_safety=True)
        with self.repo.db.transaction():
            wf = self.repo.create_workflow(
                name=req.name,
                description_nl=req.description_nl,
                spec=spec.model_dump(mode="json", by_alias=True),
                created_by=auth.user_id,
                activate=req.activate,
            )
            self.repo.append_audit(
                claim_id=None,
                actor_id=auth.user_id,
                actor_role=auth.role.value,
                event_type="WORKFLOW_COMPILED",
                payload={"workflow_id": wf["id"], "name": wf["name"], "version": wf["version"], "active": wf["is_active"]},
                trace_id=trace_id,
            )
        return {"workflow": wf}

    def list_workflow_tools(self, auth: AuthContext) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        from claimpilot.workflows.compiler import KNOWN_CONDITION_FIELDS
        return {
            "tools": workflow_tool_catalog(),
            "condition_fields": sorted(KNOWN_CONDITION_FIELDS),
            "branch_modes": ["ALL_DEPS_SUCCEED", "ANY_DEP_SUCCEEDS"],
            "on_failure": ["FAIL_WORKFLOW", "ROUTE_MANUAL_REVIEW", "CONTINUE"],
        }

    def generate_workflow(self, auth: AuthContext, req: GenerateWorkflowRequest) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        spec = compile_natural_language_workflow(
            req.description_nl,
            default_threshold=self.settings.manual_review_threshold_inr,
            settings=self.settings,
        )
        waves = validate_workflow_spec(spec, enforce_safety=True)
        return {
            "spec": spec.model_dump(mode="json", by_alias=True),
            "waves": [[step.id for step in wave] for wave in waves],
            "invariants": enforce_workflow_safety_invariants(spec),
            "diagnostics": [],
        }

    def validate_workflow(self, auth: AuthContext, spec_data: dict[str, Any]) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        try:
            spec = WorkflowSpec.model_validate(spec_data)
            waves = validate_workflow_spec(spec, enforce_safety=True)
            return {
                "valid": True,
                "waves": [[step.id for step in wave] for wave in waves],
                "invariants": enforce_workflow_safety_invariants(spec),
                "diagnostics": [],
                "offending_step_ids": [],
            }
        except Exception as exc:
            details = getattr(exc, "details", {}) or {}
            step_id = details.get("step_id")
            return {
                "valid": False,
                "waves": [],
                "invariants": [],
                "diagnostics": [{
                    "code": getattr(exc, "error_code", "WORKFLOW_SCHEMA_OR_POLICY_ERROR"),
                    "message": str(getattr(exc, "message", str(exc))),
                    "step_id": step_id,
                    "details": details,
                }],
                "offending_step_ids": [step_id] if step_id else [],
            }

    def save_workflow(self, auth: AuthContext, req: SaveWorkflowRequest, *, trace_id: str) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        spec = WorkflowSpec.model_validate(req.spec)
        waves = validate_workflow_spec(spec, enforce_safety=True)
        with self.repo.db.transaction():
            workflow = self.repo.create_workflow(
                name=req.name,
                description_nl=req.description_nl,
                spec=spec.model_dump(mode="json", by_alias=True),
                created_by=auth.user_id,
                activate=req.activate,
            )
            self.repo.append_audit(
                claim_id=None, actor_id=auth.user_id, actor_role=auth.role.value,
                event_type="WORKFLOW_GRAPH_VERSION_SAVED",
                payload={
                    "workflow_id": workflow["id"], "name": workflow["name"],
                    "version": workflow["version"], "active": workflow["is_active"],
                    "step_ids": [step.id for step in spec.steps],
                    "execution_waves": [[step.id for step in wave] for wave in waves],
                },
                trace_id=trace_id,
            )
        return {"workflow": workflow, "waves": [[step.id for step in wave] for wave in waves]}

    def simulate_workflow(self, auth: AuthContext, req: WorkflowSimulationRequest) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        spec = WorkflowSpec.model_validate(req.spec)
        return self.engine.simulate_spec(spec, req.sample_context)

    def activate_workflow(
        self,
        auth: AuthContext,
        req: ActivateWorkflowRequest,
        *,
        trace_id: str,
    ) -> dict[str, Any]:
        require_roles(auth, (UserRole.ADMIN,))
        with self.repo.db.transaction():
            wf = self.repo.activate_workflow(req.workflow_id)
            if not wf:
                raise NotFoundError(f"Workflow '{req.workflow_id}' not found.")
            self.repo.append_audit(
                claim_id=None,
                actor_id=auth.user_id,
                actor_role=auth.role.value,
                event_type="WORKFLOW_ACTIVATED",
                payload={"workflow_id": wf["id"], "name": wf["name"], "version": wf["version"]},
                trace_id=trace_id,
            )
        return {"workflow": wf}

    def list_notifications(self, auth: AuthContext) -> list[dict[str, Any]]:
        if auth.role == UserRole.CUSTOMER:
            return self.repo.list_notifications(user_id=auth.user_id)
        return self.repo.list_notifications()


    def get_workflow_job(self, auth: AuthContext, job_id: str) -> dict[str, Any]:
        job = self.repo.get_workflow_job(job_id)
        if not job:
            raise NotFoundError(f"Workflow job '{job_id}' not found.")
        claim = self.repo.get_claim(job["claim_id"])
        if not claim:
            raise NotFoundError(f"Claim '{job['claim_id']}' not found.")
        self._assert_claim_access(auth, claim)
        return {"job": job, "claim_status": claim["status"]}

    def get_claim_events(self, auth: AuthContext, claim_id: str) -> dict[str, Any]:
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise NotFoundError(f"Claim '{claim_id}' not found.")
        self._assert_claim_access(auth, claim)
        return {
            "claim_id": claim_id,
            "status": claim["status"],
            "events": self.repo.list_audit_events(claim_id),
            "workflow_runs": self.repo.list_workflow_runs(claim_id),
        }
