# ClaimPilot — Indian Motor Insurance Claims Orchestration

ClaimPilot is a motor-insurance claims workflow demo that combines a bilingual customer journey, deterministic claim processing, governed workflows and human review.

## Quick start (SQLite compatibility mode)
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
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
The document extraction and vehicle repair figures remain demonstration-grade. No live insurer, garage, surveyor or payment integrations are configured. Financial settlement uses deterministic Decimal rules only; no AI agent may approve/reject a claim or initiate payment. OCR/vision providers, general-purpose workflow branching and the visual DAG studio remain later phases. The Redis worker is an initial distributed-execution implementation and still needs operational load testing and a security review.
