"""Production Werkzeug WSGI HTTP API with RBAC-before-validation, trace IDs, and static SPA serving."""

from __future__ import annotations

import json
import mimetypes
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from pydantic import ValidationError as PydanticValidationError
from werkzeug.exceptions import HTTPException, MethodNotAllowed, NotFound
from werkzeug.routing import Map, Rule
from werkzeug.utils import secure_filename
from werkzeug.wrappers import Request, Response

from claimpilot.config import Settings
from claimpilot.domain.enums import UserRole
from claimpilot.domain.exceptions import (
    AuthenticationError,
    ClaimPilotError,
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
)
from claimpilot.infrastructure.db import Database
from claimpilot.infrastructure.repository import ClaimPilotRepository
from claimpilot.infrastructure.queue import RedisStreamWorkflowQueue, SyncInProcessQueue, WorkflowQueue
from claimpilot.infrastructure.seed import seed_demo_data
from claimpilot.infrastructure.storage import LocalObjectStorage
from claimpilot.infrastructure.telemetry import MetricsRegistry, get_logger, new_trace_id
from claimpilot.security.auth import AuthContext, decode_access_token, require_roles
from claimpilot.services.claim_service import ClaimPilotService
from claimpilot.workflows.engine import WorkflowEngine

logger = get_logger("claimpilot.http")


class ClaimPilotWSGIApp:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.metrics = MetricsRegistry()
        self.db = Database(self.settings.database_url)
        migrations_dir = Path(__file__).resolve().parents[3] / "migrations"
        self.db.run_migrations(migrations_dir)
        self.repo = ClaimPilotRepository(self.db)
        self.storage = LocalObjectStorage(self.settings.upload_dir)
        self.engine = WorkflowEngine(self.repo, self.settings, self.metrics)
        self.engine.storage = self.storage
        self.queue: WorkflowQueue
        self.queue: WorkflowQueue
        if self.settings.redis_url:
            self.queue = RedisStreamWorkflowQueue(
                self.settings.redis_url,
                stream_name=self.settings.redis_stream_name,
                consumer_group=self.settings.redis_consumer_group,
                min_idle_ms=max(1000, self.settings.worker_lease_seconds * 1000),
            )
        else:
            self.queue = SyncInProcessQueue()
        if self.settings.execution_mode == "async" and not self.settings.redis_url:
            raise RuntimeError("CLAIMPILOT_EXECUTION_MODE=async requires CLAIMPILOT_REDIS_URL.")
        self.service = ClaimPilotService(
            repo=self.repo,
            storage=self.storage,
            engine=self.engine,
            settings=self.settings,
            metrics=self.metrics,
            queue=self.queue,
        )
        if self.settings.seed_demo_data:
            seed_demo_data(self.repo, manual_review_threshold_inr=self.settings.manual_review_threshold_inr)

        self.frontend_dir = Path(self.settings.frontend_dir).resolve()
        self.url_map = Map(
            [
                Rule("/health", endpoint="health", methods=["GET"]),
                Rule("/metrics", endpoint="metrics", methods=["GET"]),
                Rule("/api/v1/auth/register", endpoint="auth_register", methods=["POST"]),
                Rule("/api/v1/auth/login", endpoint="auth_login", methods=["POST"]),
                Rule("/api/v1/auth/me", endpoint="auth_me", methods=["GET"]),
                Rule("/api/v1/policies", endpoint="policies_list", methods=["GET"]),
                Rule("/api/v1/notifications", endpoint="notifications_list", methods=["GET"]),
                Rule("/api/v1/claims", endpoint="claims_collection", methods=["GET", "POST"]),
                Rule("/api/v1/claims/<claim_id>", endpoint="claim_detail", methods=["GET"]),
                Rule("/api/v1/claims/<claim_id>/events", endpoint="claim_events", methods=["GET"]),
                Rule("/api/v1/jobs/<job_id>", endpoint="job_detail", methods=["GET"]),
                Rule("/api/v1/claims/<claim_id>/messages", endpoint="claim_messages", methods=["POST"]),
                Rule("/api/v1/claims/<claim_id>/documents", endpoint="claim_documents", methods=["POST"]),
                Rule(
                    "/api/v1/claims/<claim_id>/documents/<doc_id>",
                    endpoint="claim_document",
                    methods=["GET"],
                ),
                Rule("/api/v1/claims/<claim_id>/retry", endpoint="claim_retry", methods=["POST"]),
                Rule("/api/v1/claims/<claim_id>/assign", endpoint="claim_assign", methods=["POST"]),
                Rule("/api/v1/claims/<claim_id>/decision", endpoint="claim_decision", methods=["POST"]),
                Rule("/api/v1/workflows", endpoint="workflows_list", methods=["GET"]),
                Rule("/api/v1/workflows/tools", endpoint="workflows_tools", methods=["GET"]),
                Rule("/api/v1/workflows/generate", endpoint="workflows_generate", methods=["POST"]),
                Rule("/api/v1/workflows/validate", endpoint="workflows_validate", methods=["POST"]),
                Rule("/api/v1/workflows/save", endpoint="workflows_save", methods=["POST"]),
                Rule("/api/v1/workflows/simulate", endpoint="workflows_simulate", methods=["POST"]),
                Rule("/api/v1/workflows/compile", endpoint="workflows_compile", methods=["POST"]),
                Rule("/api/v1/workflows/activate", endpoint="workflows_activate", methods=["POST"]),
                Rule("/", endpoint="spa_index", methods=["GET"]),
                Rule("/<path:asset_path>", endpoint="spa_asset", methods=["GET"]),
            ]
        )

    def _json_response(self, payload: Any, *, status: int = 200, trace_id: str) -> Response:
        body = json.dumps(payload, default=str)
        resp = Response(body, status=status, mimetype="application/json")
        resp.headers["X-Trace-Id"] = trace_id
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    def _parse_json(self, request: Request) -> dict[str, Any]:
        raw = request.get_data(as_text=True)
        if not raw or not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValidationError("Request body must be valid JSON.") from exc
        if not isinstance(data, dict):
            raise ValidationError("Request body must be a JSON object.")
        return data

    def _validate_model(self, model_cls: type[Any], data: dict[str, Any]) -> Any:
        try:
            return model_cls.model_validate(data)
        except PydanticValidationError as exc:
            raise ValidationError("Request validation failed.", details={"errors": exc.errors()}) from exc

    def _authenticate(self, request: Request) -> AuthContext:
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise AuthenticationError("Missing or invalid Authorization Bearer token.")
        token = header[len("Bearer ") :].strip()
        if not token:
            raise AuthenticationError("Empty Bearer token.")
        return decode_access_token(token, self.settings.jwt_secret)

    def _serve_frontend(self, rel_path: str) -> Response:
        if not self.frontend_dir.exists():
            return Response("ClaimPilot API Running (Frontend not bundled)", status=200, mimetype="text/plain")
        target = (self.frontend_dir / rel_path).resolve()
        if not str(target).startswith(str(self.frontend_dir)) or not target.is_file():
            target = (self.frontend_dir / "index.html").resolve()
            if not target.is_file():
                raise NotFound()
        mime, _ = mimetypes.guess_type(str(target))
        return Response(target.read_bytes(), status=200, mimetype=mime or "application/octet-stream")

    def _dispatch(self, request: Request, trace_id: str) -> Response:
        adapter = self.url_map.bind_to_environ(request.environ)
        endpoint, values = adapter.match()

        if endpoint == "health":
            db_ok = self.db.ping()
            redis_ok = self.queue.health()
            queue_depth = self.queue.depth()
            self.metrics.set_gauge("workflow_queue_depth", queue_depth)
            body = {
                "status": "ok" if db_ok and redis_ok else "degraded",
                "service": "claimpilot",
                "env": self.settings.env,
                "db": "ok" if db_ok else "unavailable",
                "redis": "ok" if redis_ok else "not_configured_or_unavailable",
                "worker_queue_depth": queue_depth,
            }
            return self._json_response(
                body, status=200 if db_ok and redis_ok else 503, trace_id=trace_id
            )

        if endpoint == "metrics":
            self.metrics.set_gauge("workflow_queue_depth", self.queue.depth())
            if hasattr(self.queue, "dead_letter_depth"):
                self.metrics.set_gauge("workflow_dead_letter_depth", self.queue.dead_letter_depth())
            if "text/plain" in request.headers.get("Accept", "") or request.args.get("format") == "prometheus":
                resp = Response(self.metrics.to_prometheus(), status=200, mimetype="text/plain; version=0.0.4")
                resp.headers["X-Trace-Id"] = trace_id
                return resp
            return self._json_response(self.metrics.snapshot(), status=200, trace_id=trace_id)

        if endpoint == "spa_index":
            return self._serve_frontend("index.html")
        if endpoint == "spa_asset":
            asset = values["asset_path"]
            if asset.startswith("api/"):
                raise NotFound()
            return self._serve_frontend(asset)

        if endpoint == "auth_register":
            req = self._validate_model(RegisterRequest, self._parse_json(request))
            return self._json_response(self.service.register(req, trace_id), status=201, trace_id=trace_id)

        if endpoint == "auth_login":
            req = self._validate_model(LoginRequest, self._parse_json(request))
            return self._json_response(self.service.login(req, trace_id), status=200, trace_id=trace_id)

        # Authenticated endpoints below
        auth = self._authenticate(request)

        if endpoint == "auth_me":
            user = self.repo.get_user_by_id(auth.user_id)
            if not user:
                raise AuthenticationError("User no longer exists.")
            return self._json_response({"user": self.service._sanitize_user(user)}, status=200, trace_id=trace_id)

        if endpoint == "policies_list":
            return self._json_response({"policies": self.service.list_policies(auth)}, status=200, trace_id=trace_id)

        if endpoint == "notifications_list":
            return self._json_response(
                {"notifications": self.service.list_notifications(auth)}, status=200, trace_id=trace_id
            )

        if endpoint == "claims_collection":
            if request.method == "GET":
                status_filter = request.args.get("status")
                return self._json_response(
                    {"claims": self.service.list_claims(auth, status=status_filter)}, status=200, trace_id=trace_id
                )
            req = self._validate_model(CreateClaimRequest, self._parse_json(request))
            idem_key = request.headers.get("Idempotency-Key")
            status_code, body = self.service.create_claim(
                auth,
                req,
                trace_id=trace_id,
                idempotency_key=idem_key,
                request_path=request.path,
                force_sync=request.args.get("sync", "").lower() == "true",
            )
            return self._json_response(body, status=status_code, trace_id=trace_id)

        if endpoint == "claim_detail":
            return self._json_response(
                self.service.get_claim_detail(auth, values["claim_id"]), status=200, trace_id=trace_id
            )

        if endpoint == "job_detail":
            return self._json_response(
                self.service.get_workflow_job(auth, values["job_id"]), status=200, trace_id=trace_id
            )

        if endpoint == "claim_events":
            return self._json_response(
                self.service.get_claim_events(auth, values["claim_id"]), status=200, trace_id=trace_id
            )

        if endpoint == "claim_messages":
            req = self._validate_model(ChatMessageRequest, self._parse_json(request))
            return self._json_response(
                self.service.post_chat_message(auth, values["claim_id"], req, trace_id=trace_id),
                status=201,
                trace_id=trace_id,
            )

        if endpoint == "claim_documents":
            if "file" not in request.files:
                raise ValidationError("Multipart form field 'file' is required.")
            uploaded = request.files["file"]
            doc_type_raw = request.form.get("doc_type", "")
            damage_zone = request.form.get("damage_zone")
            content = uploaded.read()
            result = self.service.upload_document(
                auth,
                values["claim_id"],
                doc_type_raw=doc_type_raw,
                filename=uploaded.filename or "",
                content=content,
                declared_mime=uploaded.mimetype,
                damage_zone=damage_zone,
                trace_id=trace_id,
                force_sync=request.args.get("sync", "").lower() == "true",
            )
            return self._json_response(result, status=202 if result.get("run_status") == "QUEUED" else 201, trace_id=trace_id)

        if endpoint == "claim_document":
            document, content = self.service.get_claim_document(
                auth,
                values["claim_id"],
                values["doc_id"],
            )
            filename = document["original_filename"]
            safe_filename = secure_filename(filename) or "document"
            resp = Response(content, status=200, mimetype=document["mime_type"])
            resp.headers["Content-Disposition"] = (
                f'inline; filename="{safe_filename}"; filename*=UTF-8\'\'{quote(filename)}'
            )
            resp.headers["X-Trace-Id"] = trace_id
            resp.headers["X-Content-Type-Options"] = "nosniff"
            resp.headers["Cache-Control"] = "no-store"
            return resp

        # Handler/Admin RBAC enforced BEFORE body schema validation
        if endpoint == "claim_retry":
            require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
            req = self._validate_model(RetryWorkflowRequest, self._parse_json(request))
            return self._json_response(
                self.service.retry_claim_workflow(
                    auth, values["claim_id"], req, trace_id=trace_id,
                    force_sync=request.args.get("sync", "").lower() == "true",
                ),
                status=202 if self.settings.redis_url and request.args.get("sync", "").lower() != "true" else 200,
                trace_id=trace_id,
            )

        if endpoint == "claim_assign":
            require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
            req = self._validate_model(AssignHandlerRequest, self._parse_json(request))
            return self._json_response(
                self.service.assign_handler(auth, values["claim_id"], req, trace_id=trace_id),
                status=200,
                trace_id=trace_id,
            )

        if endpoint == "claim_decision":
            require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
            req = self._validate_model(ClaimDecisionRequest, self._parse_json(request))
            return self._json_response(
                self.service.decide_claim(auth, values["claim_id"], req, trace_id=trace_id),
                status=200,
                trace_id=trace_id,
            )

        if endpoint == "workflows_list":
            require_roles(auth, (UserRole.HANDLER, UserRole.ADMIN))
            return self._json_response({"workflows": self.service.list_workflows(auth)}, status=200, trace_id=trace_id)

        if endpoint == "workflows_tools":
            require_roles(auth, (UserRole.ADMIN,))
            return self._json_response(self.service.list_workflow_tools(auth), status=200, trace_id=trace_id)

        if endpoint == "workflows_generate":
            require_roles(auth, (UserRole.ADMIN,))
            req = self._validate_model(GenerateWorkflowRequest, self._parse_json(request))
            return self._json_response(self.service.generate_workflow(auth, req), status=200, trace_id=trace_id)

        if endpoint == "workflows_validate":
            require_roles(auth, (UserRole.ADMIN,))
            body = self._parse_json(request)
            spec = body.get("spec", body)
            if not isinstance(spec, dict):
                raise ValidationError("Workflow validation requires a spec JSON object.")
            return self._json_response(self.service.validate_workflow(auth, spec), status=200, trace_id=trace_id)

        if endpoint == "workflows_save":
            require_roles(auth, (UserRole.ADMIN,))
            req = self._validate_model(SaveWorkflowRequest, self._parse_json(request))
            return self._json_response(
                self.service.save_workflow(auth, req, trace_id=trace_id), status=201, trace_id=trace_id
            )

        if endpoint == "workflows_simulate":
            require_roles(auth, (UserRole.ADMIN,))
            req = self._validate_model(WorkflowSimulationRequest, self._parse_json(request))
            return self._json_response(self.service.simulate_workflow(auth, req), status=200, trace_id=trace_id)

        if endpoint == "workflows_compile":
            require_roles(auth, (UserRole.ADMIN,))
            req = self._validate_model(CompileWorkflowRequest, self._parse_json(request))
            return self._json_response(
                self.service.compile_workflow(auth, req, trace_id=trace_id), status=201, trace_id=trace_id
            )

        if endpoint == "workflows_activate":
            require_roles(auth, (UserRole.ADMIN,))
            req = self._validate_model(ActivateWorkflowRequest, self._parse_json(request))
            return self._json_response(
                self.service.activate_workflow(auth, req, trace_id=trace_id), status=200, trace_id=trace_id
            )

        raise NotFound()

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> Any:
        request = Request(environ)
        trace_id = request.headers.get("X-Trace-Id") or new_trace_id()
        t0 = time.perf_counter()

        try:
            response = self._dispatch(request, trace_id)
        except ClaimPilotError as exc:
            self.metrics.inc(f"http.error.{exc.error_code.lower()}")
            response = self._json_response(
                {
                    "error": {
                        "code": exc.error_code,
                        "message": exc.message,
                        "details": exc.details,
                        "trace_id": trace_id,
                    }
                },
                status=exc.status_code,
                trace_id=trace_id,
            )
        except MethodNotAllowed:
            response = self._json_response(
                {"error": {"code": "METHOD_NOT_ALLOWED", "message": "HTTP method not allowed.", "trace_id": trace_id}},
                status=405,
                trace_id=trace_id,
            )
        except HTTPException as exc:
            response = self._json_response(
                {"error": {"code": "HTTP_ERROR", "message": exc.description, "trace_id": trace_id}},
                status=exc.code or 400,
                trace_id=trace_id,
            )
        except Exception:
            logger.exception("Unhandled exception in request", extra={"extra_fields": {"trace_id": trace_id}})
            self.metrics.inc("http.error.internal")
            response = self._json_response(
                {
                    "error": {
                        "code": "INTERNAL_SERVER_ERROR",
                        "message": "An unexpected internal error occurred.",
                        "trace_id": trace_id,
                    }
                },
                status=500,
                trace_id=trace_id,
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.metrics.inc("http.requests.total")
        self.metrics.observe_ms("http.request", elapsed_ms)
        return response(environ, start_response)


def create_app(settings: Settings | None = None) -> ClaimPilotWSGIApp:
    return ClaimPilotWSGIApp(settings=settings)
