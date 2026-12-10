# ClaimPilot Architecture

## Layered Modular Monolith
1. **Domain Layer (`backend/claimpilot/domain/`)**: Pure enums, Pydantic v2 schemas, structured exceptions, and deterministic IRDAI motor claim calculation rules (`irdai_rules.py`). Zero I/O dependencies.
2. **Security Layer (`backend/claimpilot/security/`)**: PBKDF2-SHA256 hashing, HMAC-SHA256 JWT signing/verification, role checks, prompt-injection sanitization, and magic-byte file upload verification.
3. **Agent & Tool Layer (`backend/claimpilot/agents/`)**: Bilingual EN/Hindi/Hinglish NLP helper (`bilingual.py`) and 8 deterministic, auditable tool handlers (`intake_extract`, `verify_policy`, `extract_documents`, `analyze_evidence`, `assess_damage`, `route_claim`, `checker_verify`, `notify_customer`).
4. **Workflow Orchestration (`backend/claimpilot/workflows/`)**: Natural-language DAG compiler (`compiler.py`) with Kahn topological cycle detection and multi-wave parallel executor (`engine.py`) with retries, failure fallbacks (`FAIL_WORKFLOW`, `ROUTE_MANUAL_REVIEW`, `CONTINUE`), and checkpointed resume.
5. **Infrastructure Layer (`backend/claimpilot/infrastructure/`)**: SQLite WAL transactional database with idempotent SQL migrations (`migrations/001_initial.sql`), repository pattern, local content-addressed object storage, and JSON structured logging + Prometheus `/metrics`.
6. **Service & HTTP API Layer (`backend/claimpilot/services/`, `backend/claimpilot/api/`)**: Werkzeug WSGI router enforcing authentication, RBAC before body validation, `X-Trace-Id` propagation, and serving the zero-build SPA (`frontend/`).

## Default Claim DAG
```
intake
  ├──► policy_check   \
  ├──► doc_extraction  ├──► assessment ──► routing ──► checker ──► notify
  └──► evidence       /
```

## Governance Invariants
- **No Auto-Settlement**: Workflow routing terminates in `DOCS_REQUIRED`, `AWAITING_REVIEW`, `HIGH_VALUE_REVIEW`, or `INELIGIBLE`. Transitions to `APPROVED` or `REJECTED` require authenticated human action.
- **Checker Authority**: A `BLOCK` verdict from `checker_verify` prevents `HANDLER` approval; only an `ADMIN` with explicit `override_checker_block=true` and an audit reason can override.
- **Monetary Authority**: Claims exceeding `CLAIMPILOT_HANDLER_APPROVAL_LIMIT_INR` (default ₹1,00,000) require `ADMIN` approval.
