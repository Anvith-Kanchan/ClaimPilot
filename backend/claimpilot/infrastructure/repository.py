"""Data-access repository for users, policies, claims, documents, workflows, audit, and idempotency."""

from __future__ import annotations

import json
from typing import Any

from claimpilot.infrastructure.db import Database
from claimpilot.infrastructure.telemetry import new_id, utc_now_iso


def _jdump(obj: Any) -> str:
    return json.dumps(obj, default=str)


def _jload(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


class ClaimPilotRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- Users ---
    def create_user(
        self,
        *,
        user_id: str | None = None,
        email: str,
        full_name: str,
        phone: str,
        password_hash: str,
        role: str,
        preferred_language: str = "en",
    ) -> dict[str, Any]:
        uid = user_id or new_id("usr")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO users (id, email, full_name, phone, password_hash, role, preferred_language, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (uid, email.lower().strip(), full_name, phone, password_hash, role, preferred_language, now),
        )
        return self.get_user_by_id(uid)  # type: ignore[return-value]

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        return self.db.fetchone("SELECT * FROM users WHERE email = ?", (email.lower().strip(),))

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        return self.db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))

    def list_users_by_role(self, role: str) -> list[dict[str, Any]]:
        return self.db.fetchall(
            "SELECT id, email, full_name, phone, role, preferred_language, is_active, created_at FROM users WHERE role = ? ORDER BY created_at ASC",
            (role,),
        )

    # --- Policies ---
    def create_policy(self, data: dict[str, Any]) -> dict[str, Any]:
        pid = data.get("id") or new_id("pol")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO policies (
                id, policy_number, user_id, vehicle_reg_no, vehicle_make, vehicle_model,
                vehicle_year, engine_cc, chassis_no, coverage_type, idv_amount,
                zero_dep_addon, consumables_addon, voluntary_deductible, ncb_percent,
                status, valid_from, valid_to, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                data["policy_number"],
                data["user_id"],
                data["vehicle_reg_no"],
                data["vehicle_make"],
                data["vehicle_model"],
                int(data["vehicle_year"]),
                int(data["engine_cc"]),
                data["chassis_no"],
                data["coverage_type"],
                str(data["idv_amount"]),
                1 if data.get("zero_dep_addon") else 0,
                1 if data.get("consumables_addon") else 0,
                str(data.get("voluntary_deductible", "0.00")),
                int(data.get("ncb_percent", 0)),
                data["status"],
                data["valid_from"],
                data["valid_to"],
                now,
            ),
        )
        return self.get_policy(pid)  # type: ignore[return-value]

    def _hydrate_policy(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        row["zero_dep_addon"] = bool(row["zero_dep_addon"])
        row["consumables_addon"] = bool(row["consumables_addon"])
        return row

    def get_policy(self, policy_id: str) -> dict[str, Any] | None:
        return self._hydrate_policy(self.db.fetchone("SELECT * FROM policies WHERE id = ?", (policy_id,)))

    def list_policies_for_user(self, user_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetchall("SELECT * FROM policies WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
        return [self._hydrate_policy(r) for r in rows if r]  # type: ignore[misc]

    def list_all_policies(self) -> list[dict[str, Any]]:
        rows = self.db.fetchall("SELECT * FROM policies ORDER BY created_at DESC")
        return [self._hydrate_policy(r) for r in rows if r]  # type: ignore[misc]

    # --- Workflows ---
    def create_workflow(
        self,
        *,
        workflow_id: str | None = None,
        name: str,
        description_nl: str,
        spec: dict[str, Any],
        created_by: str,
        activate: bool = True,
    ) -> dict[str, Any]:
        row = self.db.fetchone("SELECT COALESCE(MAX(version), 0) AS max_ver FROM workflows WHERE name = ?", (name,))
        next_ver = int(row["max_ver"]) + 1 if row else 1
        wid = workflow_id or new_id("wf")
        now = utc_now_iso()
        if activate:
            self.db.execute("UPDATE workflows SET is_active = 0 WHERE is_active = 1")
        self.db.execute(
            """
            INSERT INTO workflows (id, name, version, description_nl, spec_json, is_active, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (wid, name, next_ver, description_nl, _jdump(spec), 1 if activate else 0, created_by, now),
        )
        return self.get_workflow(wid)  # type: ignore[return-value]

    def _hydrate_workflow(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        row["is_active"] = bool(row["is_active"])
        row["spec"] = _jload(row.pop("spec_json", "{}"), {})
        return row

    def get_workflow(self, workflow_id: str) -> dict[str, Any] | None:
        return self._hydrate_workflow(self.db.fetchone("SELECT * FROM workflows WHERE id = ?", (workflow_id,)))

    def get_active_workflow(self) -> dict[str, Any] | None:
        return self._hydrate_workflow(
            self.db.fetchone("SELECT * FROM workflows WHERE is_active = 1 ORDER BY created_at DESC LIMIT 1")
        )

    def list_workflows(self) -> list[dict[str, Any]]:
        rows = self.db.fetchall("SELECT * FROM workflows ORDER BY is_active DESC, created_at DESC")
        return [self._hydrate_workflow(r) for r in rows if r]  # type: ignore[misc]

    def activate_workflow(self, workflow_id: str) -> dict[str, Any] | None:
        wf = self.get_workflow(workflow_id)
        if not wf:
            return None
        self.db.execute("UPDATE workflows SET is_active = 0 WHERE is_active = 1")
        self.db.execute("UPDATE workflows SET is_active = 1 WHERE id = ?", (workflow_id,))
        return self.get_workflow(workflow_id)

    # --- Claims ---
    def _hydrate_claim(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        row["third_party_involved"] = bool(row["third_party_involved"])
        row["drivable"] = bool(row["drivable"])
        row["damaged_zones"] = _jload(row.pop("damaged_zones_json", "[]"), [])
        row["required_docs"] = _jload(row.pop("required_docs_json", "[]"), [])
        row["missing_docs"] = _jload(row.pop("missing_docs_json", "[]"), [])
        row["follow_up_questions"] = _jload(row.pop("follow_up_questions_json", "[]"), [])
        row["intake_summary"] = _jload(row.pop("intake_summary_json", None), None)
        row["assessment"] = _jload(row.pop("assessment_json", None), None)
        row["settlement_breakdown"] = _jload(row.pop("settlement_breakdown_json", None), None)
        row["checker_report"] = _jload(row.pop("checker_report_json", None), None)
        return row

    def create_claim(self, data: dict[str, Any]) -> dict[str, Any]:
        cid = data.get("id") or new_id("clm")
        claim_number = data.get("claim_number") or f"CP-2026-{cid[-6:].upper()}"
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO claims (
                id, claim_number, policy_id, customer_id, assigned_handler_id, language, status,
                incident_date, incident_location, incident_description, incident_type,
                damaged_zones_json, third_party_involved, drivable,
                required_docs_json, missing_docs_json, follow_up_questions_json,
                workflow_id, workflow_version, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                claim_number,
                data["policy_id"],
                data["customer_id"],
                data.get("assigned_handler_id"),
                data.get("language", "en"),
                data.get("status", "SUBMITTED"),
                data["incident_date"],
                data["incident_location"],
                data["incident_description"],
                data.get("incident_type", "collision"),
                _jdump(data.get("damaged_zones", [])),
                1 if data.get("third_party_involved") else 0,
                1 if data.get("drivable", True) else 0,
                _jdump(data.get("required_docs", [])),
                _jdump(data.get("missing_docs", [])),
                _jdump(data.get("follow_up_questions", [])),
                data.get("workflow_id"),
                data.get("workflow_version"),
                now,
                now,
            ),
        )
        return self.get_claim(cid)  # type: ignore[return-value]

    def get_claim(self, claim_id: str) -> dict[str, Any] | None:
        return self._hydrate_claim(self.db.fetchone("SELECT * FROM claims WHERE id = ?", (claim_id,)))

    def list_claims(
        self,
        *,
        customer_id: str | None = None,
        status: str | None = None,
        assigned_handler_id: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT * FROM claims
            WHERE (CAST(? AS TEXT) IS NULL OR customer_id = ?)
              AND (CAST(? AS TEXT) IS NULL OR status = ?)
              AND (CAST(? AS TEXT) IS NULL OR assigned_handler_id = ?)
            ORDER BY created_at DESC
            """,
            (customer_id or None, customer_id or None, status or None, status or None,
             assigned_handler_id or None, assigned_handler_id or None),
        )
        return [self._hydrate_claim(row) for row in rows if row]  # type: ignore[misc]

    def update_claim(self, claim_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        # SQL identifiers are selected only from this fixed allowlist.
        statements = {
            "status": "UPDATE claims SET status = ? WHERE id = ?",
            "language": "UPDATE claims SET language = ? WHERE id = ?",
            "incident_type": "UPDATE claims SET incident_type = ? WHERE id = ?",
            "assigned_handler_id": "UPDATE claims SET assigned_handler_id = ? WHERE id = ?",
            "priority": "UPDATE claims SET priority = ? WHERE id = ?",
            "incident_date": "UPDATE claims SET incident_date = ? WHERE id = ?",
            "incident_location": "UPDATE claims SET incident_location = ? WHERE id = ?",
            "incident_description": "UPDATE claims SET incident_description = ? WHERE id = ?",
            "third_party_involved": "UPDATE claims SET third_party_involved = ? WHERE id = ?",
            "drivable": "UPDATE claims SET drivable = ? WHERE id = ?",
            "estimated_settlement": "UPDATE claims SET estimated_settlement = ? WHERE id = ?",
            "decision_reason": "UPDATE claims SET decision_reason = ? WHERE id = ?",
            "decided_by": "UPDATE claims SET decided_by = ? WHERE id = ?",
            "decided_at": "UPDATE claims SET decided_at = ? WHERE id = ?",
            "workflow_id": "UPDATE claims SET workflow_id = ? WHERE id = ?",
            "workflow_version": "UPDATE claims SET workflow_version = ? WHERE id = ?",
            "damaged_zones": "UPDATE claims SET damaged_zones_json = ? WHERE id = ?",
            "required_docs": "UPDATE claims SET required_docs_json = ? WHERE id = ?",
            "missing_docs": "UPDATE claims SET missing_docs_json = ? WHERE id = ?",
            "follow_up_questions": "UPDATE claims SET follow_up_questions_json = ? WHERE id = ?",
            "intake_summary": "UPDATE claims SET intake_summary_json = ? WHERE id = ?",
            "assessment": "UPDATE claims SET assessment_json = ? WHERE id = ?",
            "settlement_breakdown": "UPDATE claims SET settlement_breakdown_json = ? WHERE id = ?",
            "checker_report": "UPDATE claims SET checker_report_json = ? WHERE id = ?",
        }
        json_fields = {
            "damaged_zones", "required_docs", "missing_docs", "follow_up_questions",
            "intake_summary", "assessment", "settlement_breakdown", "checker_report",
        }
        boolean_fields = {"third_party_involved", "drivable"}
        with self.db.transaction():
            for field_name, value in updates.items():
                statement = statements.get(field_name)
                if statement is None:
                    raise ValueError(f"Unsupported claim update field: {field_name}")
                if field_name in json_fields:
                    value = _jdump(value) if value is not None else None
                elif field_name in boolean_fields:
                    value = 1 if value else 0
                elif field_name == "estimated_settlement" and value is not None:
                    value = str(value)
                self.db.execute(statement, (value, claim_id))
            self.db.execute("UPDATE claims SET updated_at = ? WHERE id = ?", (utc_now_iso(), claim_id))
        return self.get_claim(claim_id)  # type: ignore[return-value]

    # --- Messages ---
    def add_message(
        self,
        *,
        claim_id: str,
        sender_role: str,
        language: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        mid = new_id("msg")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO claim_messages (id, claim_id, sender_role, language, content, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (mid, claim_id, sender_role, language, content, _jdump(metadata or {}), now),
        )
        row = self.db.fetchone("SELECT * FROM claim_messages WHERE id = ?", (mid,))
        assert row is not None
        row["metadata"] = _jload(row.pop("metadata_json", "{}"), {})
        return row

    def list_messages(self, claim_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM claim_messages WHERE claim_id = ? ORDER BY created_at ASC", (claim_id,)
        )
        for r in rows:
            r["metadata"] = _jload(r.pop("metadata_json", "{}"), {})
        return rows

    # --- Documents ---
    def add_document(self, data: dict[str, Any]) -> dict[str, Any]:
        did = data.get("id") or new_id("doc")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO claim_documents (
                id, claim_id, doc_type, original_filename, storage_key, mime_type, size_bytes,
                sha256_hash, damage_zone, extracted_data_json, confidence_score,
                validation_status, uploaded_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                did,
                data["claim_id"],
                data["doc_type"],
                data["original_filename"],
                data["storage_key"],
                data["mime_type"],
                int(data["size_bytes"]),
                data["sha256_hash"],
                data.get("damage_zone"),
                _jdump(data.get("extracted_data", {})),
                float(data.get("confidence_score", 0.0)),
                data.get("validation_status", "PENDING"),
                data["uploaded_by"],
                now,
            ),
        )
        return self.get_document(did)  # type: ignore[return-value]

    def _hydrate_document(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        row["extracted_data"] = _jload(row.pop("extracted_data_json", "{}"), {})
        row["vision_analysis"] = _jload(row.pop("vision_analysis_json", None), None)
        return row

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        return self._hydrate_document(self.db.fetchone("SELECT * FROM claim_documents WHERE id = ?", (doc_id,)))

    def list_documents(self, claim_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM claim_documents WHERE claim_id = ? ORDER BY created_at ASC", (claim_id,)
        )
        return [self._hydrate_document(r) for r in rows if r]  # type: ignore[misc]

    def find_documents_by_hash(
        self, sha256_hash: str, *, exclude_claim_id: str | None = None
    ) -> list[dict[str, Any]]:
        if exclude_claim_id:
            rows = self.db.fetchall(
                "SELECT * FROM claim_documents WHERE sha256_hash = ? AND claim_id != ? ORDER BY created_at ASC",
                (sha256_hash, exclude_claim_id),
            )
        else:
            rows = self.db.fetchall(
                "SELECT * FROM claim_documents WHERE sha256_hash = ? ORDER BY created_at ASC",
                (sha256_hash,),
            )
        return [self._hydrate_document(r) for r in rows if r]  # type: ignore[misc]

    def update_document_extraction(
        self,
        doc_id: str,
        *,
        extracted_data: dict[str, Any],
        confidence_score: float,
        validation_status: str,
    ) -> dict[str, Any]:
        self.db.execute(
            """
            UPDATE claim_documents
            SET extracted_data_json = ?, confidence_score = ?, validation_status = ?
            WHERE id = ?
            """,
            (_jdump(extracted_data), float(confidence_score), validation_status, doc_id),
        )
        return self.get_document(doc_id)  # type: ignore[return-value]


    def update_document_intelligence(
        self, doc_id: str, *, extracted_data: dict[str, Any] | None = None,
        confidence_score: float | None = None, validation_status: str | None = None,
        phash: str | None = None, ocr_provider: str | None = None,
        vision_analysis: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        with self.db.transaction():
            if extracted_data is not None:
                self.db.execute("UPDATE claim_documents SET extracted_data_json = ? WHERE id = ?", (_jdump(extracted_data), doc_id))
            if confidence_score is not None:
                self.db.execute("UPDATE claim_documents SET confidence_score = ? WHERE id = ?", (float(confidence_score), doc_id))
            if validation_status is not None:
                self.db.execute("UPDATE claim_documents SET validation_status = ? WHERE id = ?", (validation_status, doc_id))
            if phash is not None or vision_analysis is not None:
                self.db.execute("UPDATE claim_documents SET phash = ?, vision_analysis_json = ? WHERE id = ?", (phash, _jdump(vision_analysis or {}), doc_id))
            if ocr_provider is not None:
                self.db.execute("UPDATE claim_documents SET ocr_provider = ? WHERE id = ?", (ocr_provider, doc_id))
        return self.get_document(doc_id)

    def list_documents_with_phash(self, *, exclude_claim_id: str | None = None) -> list[dict[str, Any]]:
        if exclude_claim_id:
            rows = self.db.fetchall(
                "SELECT * FROM claim_documents WHERE phash IS NOT NULL AND claim_id != ? ORDER BY created_at ASC",
                (exclude_claim_id,),
            )
        else:
            rows = self.db.fetchall(
                "SELECT * FROM claim_documents WHERE phash IS NOT NULL ORDER BY created_at ASC"
            )
        return [self._hydrate_document(row) for row in rows if row]  # type: ignore[misc]

    # --- Workflow escalation, assignment and compliance records ---
    def create_claim_escalation(
        self, *, claim_id: str, escalation_type: str, priority: str, reason: str, trace_id: str
    ) -> dict[str, Any]:
        eid = new_id("esc")
        self.db.execute(
            """INSERT INTO claim_escalations
               (id, claim_id, escalation_type, priority, reason, status, trace_id, created_at)
               VALUES (?, ?, ?, ?, ?, 'OPEN', ?, ?)""",
            (eid, claim_id, escalation_type, priority, reason, trace_id, utc_now_iso()),
        )
        return self.db.fetchone("SELECT * FROM claim_escalations WHERE id = ?", (eid,)) or {}

    def create_claim_assignment(
        self, *, claim_id: str, queue: str, reason: str, trace_id: str
    ) -> dict[str, Any]:
        aid = new_id("asg")
        self.db.execute(
            """INSERT INTO claim_assignments
               (id, claim_id, queue, reason, status, trace_id, created_at)
               VALUES (?, ?, ?, ?, 'PENDING_ASSIGNMENT', ?, ?)""",
            (aid, claim_id, queue, reason, trace_id, utc_now_iso()),
        )
        return self.db.fetchone("SELECT * FROM claim_assignments WHERE id = ?", (aid,)) or {}

    def create_compliance_note(
        self, *, claim_id: str, reference: str, category: str, note: str, trace_id: str
    ) -> dict[str, Any]:
        nid = new_id("cmp")
        self.db.execute(
            """INSERT INTO claim_compliance_notes
               (id, claim_id, reference, category, note, trace_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (nid, claim_id, reference, category, note, trace_id, utc_now_iso()),
        )
        return self.db.fetchone("SELECT * FROM claim_compliance_notes WHERE id = ?", (nid,)) or {}

    # --- Workflow Runs & Step Runs ---
    def create_workflow_run(
        self,
        *,
        claim_id: str,
        workflow_id: str,
        workflow_version: int,
        trace_id: str,
        context: dict[str, Any] | None = None,
        status: str = "RUNNING",
    ) -> dict[str, Any]:
        rid = new_id("wfr")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO workflow_runs (
                id, claim_id, workflow_id, workflow_version, status, context_json, trace_id, started_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (rid, claim_id, workflow_id, int(workflow_version), status, _jdump(context or {}), trace_id, now),
        )
        return self.get_workflow_run(rid)  # type: ignore[return-value]

    def _hydrate_run(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        row["context"] = _jload(row.pop("context_json", "{}"), {})
        return row

    def get_workflow_run(self, run_id: str) -> dict[str, Any] | None:
        return self._hydrate_run(self.db.fetchone("SELECT * FROM workflow_runs WHERE id = ?", (run_id,)))

    def get_latest_workflow_run(self, claim_id: str) -> dict[str, Any] | None:
        return self._hydrate_run(
            self.db.fetchone(
                "SELECT * FROM workflow_runs WHERE claim_id = ? ORDER BY started_at DESC LIMIT 1", (claim_id,)
            )
        )

    def list_workflow_runs(self, claim_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM workflow_runs WHERE claim_id = ? ORDER BY started_at DESC", (claim_id,)
        )
        result = []
        for r in rows:
            hr = self._hydrate_run(r)
            if hr:
                hr["steps"] = self.list_step_runs(hr["id"])
                result.append(hr)
        return result

    def update_workflow_run(
        self, run_id: str, *, status: str | None = None, context: dict[str, Any] | None = None,
        current_step_id: str | None = None, error_message: str | None = None, completed: bool = False,
    ) -> dict[str, Any]:
        statements = (
            ("status", "UPDATE workflow_runs SET status = ? WHERE id = ?", status),
            ("context", "UPDATE workflow_runs SET context_json = ? WHERE id = ?", _jdump(context) if context is not None else None),
            ("current_step_id", "UPDATE workflow_runs SET current_step_id = ? WHERE id = ?", current_step_id),
            ("error_message", "UPDATE workflow_runs SET error_message = ? WHERE id = ?", error_message),
        )
        with self.db.transaction():
            for _name, statement, value in statements:
                if value is not None:
                    self.db.execute(statement, (value, run_id))
            if completed:
                self.db.execute("UPDATE workflow_runs SET completed_at = ? WHERE id = ?", (utc_now_iso(), run_id))
        return self.get_workflow_run(run_id)  # type: ignore[return-value]

    def record_step_run(
        self,
        *,
        run_id: str,
        step_id: str,
        tool_name: str,
        attempt_count: int = 1,
        status: str,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        confidence_score: float | None = None,
        error_message: str | None = None,
        duration_ms: int = 0,
    ) -> dict[str, Any]:
        sid = new_id("stp")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO workflow_step_runs (
                id, run_id, step_id, tool_name, attempt_count, status,
                input_json, output_json, confidence_score, error_message,
                duration_ms, started_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                run_id,
                step_id,
                tool_name,
                int(attempt_count),
                status,
                _jdump(input_data or {}),
                _jdump(output_data or {}),
                confidence_score,
                error_message,
                int(duration_ms),
                now,
                now,
            ),
        )
        row = self.db.fetchone("SELECT * FROM workflow_step_runs WHERE id = ?", (sid,))
        assert row is not None
        row["input"] = _jload(row.pop("input_json", "{}"), {})
        row["output"] = _jload(row.pop("output_json", "{}"), {})
        return row

    def list_step_runs(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM workflow_step_runs WHERE run_id = ? ORDER BY started_at ASC, attempt_count ASC", (run_id,)
        )
        for r in rows:
            r["input"] = _jload(r.pop("input_json", "{}"), {})
            r["output"] = _jload(r.pop("output_json", "{}"), {})
        return rows

    # --- Audit Events (Append-Only) ---
    def append_audit(
        self,
        *,
        claim_id: str | None,
        actor_id: str | None,
        actor_role: str,
        event_type: str,
        payload: dict[str, Any] | None,
        trace_id: str,
    ) -> dict[str, Any]:
        aid = new_id("aud")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO audit_events (id, claim_id, actor_id, actor_role, event_type, payload_json, trace_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (aid, claim_id, actor_id, actor_role, event_type, _jdump(payload or {}), trace_id, now),
        )
        row = self.db.fetchone("SELECT * FROM audit_events WHERE id = ?", (aid,))
        assert row is not None
        row["payload"] = _jload(row.pop("payload_json", "{}"), {})
        return row

    def list_audit_events(self, claim_id: str) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM audit_events WHERE claim_id = ? ORDER BY created_at ASC", (claim_id,)
        )
        for r in rows:
            r["payload"] = _jload(r.pop("payload_json", "{}"), {})
        return rows

    # --- Notifications ---
    def add_notification(
        self,
        *,
        claim_id: str,
        user_id: str,
        language: str,
        title: str,
        body: str,
        channel: str = "IN_APP",
    ) -> dict[str, Any]:
        nid = new_id("ntf")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO notifications (id, claim_id, user_id, language, channel, title, body, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (nid, claim_id, user_id, language, channel, title, body, now),
        )
        return self.db.fetchone("SELECT * FROM notifications WHERE id = ?", (nid,))  # type: ignore[return-value]

    def list_notifications(self, *, user_id: str | None = None, claim_id: str | None = None) -> list[dict[str, Any]]:
        return self.db.fetchall(
            """
            SELECT * FROM notifications
            WHERE (CAST(? AS TEXT) IS NULL OR user_id = ?)
              AND (CAST(? AS TEXT) IS NULL OR claim_id = ?)
            ORDER BY created_at DESC
            """,
            (user_id or None, user_id or None, claim_id or None, claim_id or None),
        )

    # --- Idempotency Keys ---
    def get_idempotency_record(self, key: str, user_id: str, request_path: str) -> dict[str, Any] | None:
        row = self.db.fetchone(
            """
            SELECT * FROM idempotency_keys
            WHERE idempotency_key = ? AND user_id = ? AND request_path = ?
            """,
            (key, user_id, request_path),
        )
        if row:
            row["response"] = _jload(row.pop("response_json", "{}"), {})
        return row

    def save_idempotency_record(
        self,
        *,
        key: str,
        user_id: str,
        request_path: str,
        request_hash: str,
        status_code: int,
        response: dict[str, Any],
    ) -> None:
        self.db.execute(
            """
            INSERT INTO idempotency_keys (
                idempotency_key, user_id, request_path, request_hash, status_code, response_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (idempotency_key, user_id, request_path) DO UPDATE SET
                request_hash = excluded.request_hash,
                status_code = excluded.status_code,
                response_json = excluded.response_json,
                created_at = excluded.created_at
            """,
            (key, user_id, request_path, request_hash, int(status_code), _jdump(response), utc_now_iso()),
        )


    # --- Durable workflow jobs ---
    def create_workflow_job(
        self,
        *,
        claim_id: str,
        run_id: str,
        workflow_id: str,
        trace_id: str,
        payload: dict[str, Any],
        max_attempts: int = 5,
    ) -> dict[str, Any]:
        jid = new_id("job")
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO workflow_jobs (
                id, claim_id, run_id, workflow_id, status, attempt_count, max_attempts,
                payload_json, trace_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'QUEUED', 0, ?, ?, ?, ?, ?)
            """,
            (jid, claim_id, run_id, workflow_id, int(max_attempts), _jdump(payload), trace_id, now, now),
        )
        return self.get_workflow_job(jid)  # type: ignore[return-value]

    def get_workflow_job(self, job_id: str) -> dict[str, Any] | None:
        row = self.db.fetchone("SELECT * FROM workflow_jobs WHERE id = ?", (job_id,))
        if not row:
            return None
        row["payload"] = _jload(row.pop("payload_json", "{}"), {})
        return row

    def update_workflow_job(self, job_id: str, **updates: Any) -> dict[str, Any] | None:
        statements = {
            "status": "UPDATE workflow_jobs SET status = ? WHERE id = ?",
            "run_id": "UPDATE workflow_jobs SET run_id = ? WHERE id = ?",
            "attempt_count": "UPDATE workflow_jobs SET attempt_count = ? WHERE id = ?",
            "lease_owner": "UPDATE workflow_jobs SET lease_owner = ? WHERE id = ?",
            "lease_expires_at": "UPDATE workflow_jobs SET lease_expires_at = ? WHERE id = ?",
            "last_error": "UPDATE workflow_jobs SET last_error = ? WHERE id = ?",
            "max_attempts": "UPDATE workflow_jobs SET max_attempts = ? WHERE id = ?",
        }
        fields = [(key, value) for key, value in updates.items() if key in statements]
        if not fields:
            return self.get_workflow_job(job_id)
        with self.db.transaction():
            for key, value in fields:
                self.db.execute(statements[key], (value, job_id))
            self.db.execute("UPDATE workflow_jobs SET updated_at = ? WHERE id = ?", (utc_now_iso(), job_id))
        return self.get_workflow_job(job_id)

    def acquire_workflow_job_lease(
        self, job_id: str, *, worker_id: str, lease_seconds: int
    ) -> dict[str, Any] | None:
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        expires = (now + timedelta(seconds=lease_seconds)).isoformat()
        with self.db.transaction():
            current = self.get_workflow_job(job_id)
            if not current:
                return None
            terminal = {"COMPLETED", "DEAD_LETTER"}
            if current["status"] in terminal:
                return None
            if current.get("lease_expires_at") and current["lease_expires_at"] >= now_iso:
                return None
            # Conditional update is the concurrency gate across workers.
            self.db.execute(
                """
                UPDATE workflow_jobs
                SET status = 'CLAIMED', lease_owner = ?, lease_expires_at = ?,
                    attempt_count = attempt_count + 1, updated_at = ?
                WHERE id = ? AND status NOT IN ('COMPLETED', 'DEAD_LETTER')
                  AND (lease_expires_at IS NULL OR lease_expires_at < ?)
                """,
                (worker_id, expires, now_iso, job_id, now_iso),
            )
            leased = self.get_workflow_job(job_id)
            if leased and leased.get("lease_owner") == worker_id:
                leased["_previous_lease_owner"] = current.get("lease_owner")
                return leased
            return None

    def renew_workflow_job_lease(
        self, job_id: str, *, worker_id: str, lease_seconds: int
    ) -> bool:
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        expires = (now + timedelta(seconds=lease_seconds)).isoformat()
        self.db.execute(
            """
            UPDATE workflow_jobs
            SET lease_expires_at = ?, updated_at = ?
            WHERE id = ? AND lease_owner = ? AND status IN ('CLAIMED', 'RUNNING')
            """,
            (expires, now.isoformat(), job_id, worker_id),
        )
        row = self.get_workflow_job(job_id)
        return bool(row and row.get("lease_owner") == worker_id and row.get("lease_expires_at") == expires)
