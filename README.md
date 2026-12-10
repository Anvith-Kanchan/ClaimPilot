# ClaimPilot — Indian Motor Insurance Claims Orchestration

ClaimPilot is a motor-insurance claims workflow demo that combines a bilingual customer journey, deterministic claim processing, governed workflows and human review.

## Quick start (SQLite compatibility mode)
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
# The application loads .env automatically for local development.
PYTHONPATH=backend python -m claimpilot.main
```
Open http://localhost:8000. Copy .env.example to .env and configure environment variables as needed. The app defaults to SQLite and synchronous in-process execution.

## PostgreSQL mode
```bash
docker compose up -d postgres
```
Set CLAIMPILOT_DB_URL to postgresql://claimpilot:claimpilot-local-only@localhost:5432/claimpilot, then start the API. Compose credentials are local-only and must be replaced before deployment.

Migration operations:
```bash
PYTHONPATH=backend python -m claimpilot.infrastructure.migrations status
PYTHONPATH=backend python -m claimpilot.infrastructure.migrations up
PYTHONPATH=backend python -m claimpilot.infrastructure.migrations down
```

## Tests
```bash
PYTHONPATH=backend pytest -v tests
TEST_POSTGRES_URL=postgresql://... PYTHONPATH=backend pytest -v -m postgres
```
PostgreSQL integration tests skip unless TEST_POSTGRES_URL is configured.

## Distributed execution (PostgreSQL + Redis)

The Compose stack runs PostgreSQL 16, Redis 7, the API and a dedicated worker:

```bash
docker compose up --build
```

When Redis is configured, claim submission, document uploads and manual retries are queued and return `202 Accepted`; append `?sync=true` for synchronous compatibility. Poll `GET /api/v1/jobs/{job_id}` and `GET /api/v1/claims/{claim_id}/events` to see job state and workflow/audit history. A worker can also be started with `PYTHONPATH=backend python -m claimpilot.worker`.

Workers use Redis Streams consumer groups, DB-backed leases and heartbeats, per-wave checkpoints, idle-message reclamation and a dead-letter stream. SQLite plus synchronous execution remains the default when Redis is not configured.

## OCR and image evidence analysis

The offline default extracts embedded PDF text with pypdf and applies a bounded field parser. The optional local OCR provider adds Tesseract for scanned files. Local image analysis validates decoding/dimensions, records basic quality signals and computes perceptual hashes for near-duplicate detection; it intentionally does not claim to identify damage zones. A configured multimodal endpoint may suggest damaged parts/zones for human review.

Set `CLAIMPILOT_OCR_PROVIDER=local` for local OCR, or `CLAIMPILOT_OCR_PROVIDER=cloud` with `CLAIMPILOT_OCR_API_URL` and `CLAIMPILOT_AI_API_KEY` for the JSON document endpoint. Set `CLAIMPILOT_VISION_PROVIDER=cloud` with `CLAIMPILOT_VISION_API_URL` and the same key for multimodal image inspection. Responses are Pydantic-validated and the providers fall back to local/offline analysis on errors. The OCR extra requires system Tesseract/Poppler for scanned PDFs.

OCR/Vision only extract evidence candidates. **Every rupee calculation remains in `domain/irdai_rules.py`**. A repair quote total without itemized parts/labour is not split into invented values or used as a payout input.

## Optional extras
- OCR: pip install -e ".[ocr]" (also requires system Tesseract/Poppler for scanned files).
- Development: pip install -e ".[dev]".

## Demo credentials
| Role | Email | Password |
|---|---|---|
| Customer (EN) | arjun.mehta@example.in | Customer@123 |
| Customer (HI) | meera.iyer@example.in | Customer@123 |
| Claims Handler | priya.sharma@claimpilot.in | Handler@123 |
| Admin | vikram.rao@claimpilot.in | Admin@123 |

These demo credentials and rules are not suitable for production. Disable demo seeding and replace local-only secrets before deployment.

## Scope and safeguards
The document extraction and repair-estimate values remain evidence candidates and require human review; no live insurer, garage, surveyor or payment integration is configured. Financial settlement uses deterministic Decimal rules only. No agent, tool, workflow or worker can approve/reject a claim or initiate payment. The Redis worker and visual workflow editor are implemented, but still require insurer-specific integration, load testing, operational alerting and independent security review.


## Environment configuration

Copy `.env.example` for local use. SQLite and synchronous execution are the defaults; PostgreSQL/Redis are opt-in locally and enabled by the Compose stack. Important settings:

| Variable | Local default | Purpose |
|---|---|---|
| `CLAIMPILOT_DB_URL` | `sqlite:///./data/claimpilot.db` | SQLite or PostgreSQL connection |
| `CLAIMPILOT_REDIS_URL` | empty | Redis Streams connection |
| `CLAIMPILOT_EXECUTION_MODE` | `sync` | `sync` or `async` |
| `CLAIMPILOT_JWT_SECRET` | development placeholder | Replace with a unique secret |
| `CLAIMPILOT_DB_POOL_MIN_SIZE` / `MAX_SIZE` | `1` / `10` | PostgreSQL pool bounds |
| `CLAIMPILOT_WORKER_LEASE_SECONDS` / `HEARTBEAT_SECONDS` | `90` / `20` | Worker lease and renewal |
| `CLAIMPILOT_OCR_PROVIDER` | `heuristic` | `heuristic`, `local` or `cloud` |
| `CLAIMPILOT_VISION_PROVIDER` | `local` | `local` or `cloud` |
| `CLAIMPILOT_OCR_API_URL` / `VISION_API_URL` | empty | Optional external evidence endpoint URLs |
| `CLAIMPILOT_AI_API_KEY` | empty | API key for configured OCR/Vision/workflow synthesis services |
| `CLAIMPILOT_WORKFLOW_LLM_API_URL` | empty | Optional JSON WorkflowSpec synthesis endpoint |

The workflow synthesizer expects an endpoint that accepts the request body/schema supplied by ClaimPilot and returns a `WorkflowSpec` JSON object. If unavailable or invalid, the deterministic offline compiler is used. Cloud OCR/Vision endpoints must return the documented Pydantic response shape. Use a secret manager for production credentials; never commit real secrets or rely on the example credentials.

## CI/CD verification

The `.github/workflows/ci.yml` pipeline has parallel jobs for:
- Python 3.11/3.12 Ruff and mypy checks.
- Unit/API coverage gate.
- Authentication, RBAC, prompt-injection, upload and workflow safety tests; Bandit and pip-audit.
- PostgreSQL 16 migration/repository integration.
- Redis 7 worker, lease recovery and dead-letter integration.
- Docker Compose validation, image build and API health smoke test.

Run the local fast suite with `PYTHONPATH=backend pytest -v -m "not postgres and not redis"`. Install `.[dev]` for Ruff, mypy, Bandit, pip-audit and coverage tools. Use `.[ocr]` plus system Tesseract/Poppler for local OCR on scanned documents.


## Admin workflow studio

Admins can open **No-Code Workflows** to generate a proposal from a natural-language policy, inspect the tool palette, drag and position nodes, edit dependencies and join semantics, configure retry/failure policies, define ALL/ANY/NOT conditions, edit the JSON source, validate, simulate, save a version and optionally activate it. Handlers can view saved workflow versions but do not receive the authoring controls. Every saved or activated workflow version writes an audit event with the request trace ID.

The offline compiler supports the built-in motor-claims policy patterns and explicit clauses such as `WHEN policy is eligible THEN flag fraud for SIU ELSE log a compliance note`. It is intentionally bounded to registered tools, known output fields, a maximum of 25 workflow steps, 1–5 retries, bounded condition depth/size and regex safety checks. More advanced policies can be authored through the JSON source view or synthesized by a configured workflow JSON endpoint. The remote synthesis endpoint must return a `WorkflowSpec` object in the response body (or `{"spec": ...}`); failed or unavailable synthesis falls back to the offline compiler. It does not grant an agent the authority to approve or reject a claim.

In asynchronous mode, the client polls the authenticated job and claim-events endpoints and displays the background state, step progress and current step. A queued submission is not presented as completed.

## Deployment boundary

This repository is a production-oriented reference implementation, not a certified insurer production deployment. Before handling real policyholder data, configure a secret manager, TLS/reverse proxy, durable object storage, backups/restore drills, structured log shipping, alert routing, load and failure testing, retention policy, and insurer-specific legal/regulatory controls. Demo accounts and local Compose passwords must not be used outside development.
