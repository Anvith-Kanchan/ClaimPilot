# ClaimPilot — Production-Grade Agentic Indian Motor Insurance Claims Platform

ClaimPilot is an end-to-end motor accident insurance claims platform built around deterministic IRDAI settlement math, parallel DAG workflow orchestration with retries and resumable recovery, independent maker-checker verification, bilingual (English / Hindi / Hinglish) customer intake & chat, and human-in-the-loop governance.

## Key Capabilities
- **Deterministic IRDAI Financial Engine (`backend/claimpilot/domain/irdai_rules.py`)**: All currency arithmetic uses `Decimal` with `ROUND_HALF_UP`. Enforces policy validity, comprehensive vs. third-party-only coverage, compulsory deductibles (₹1,000 for `<=1500cc`, ₹2,000 for `>1500cc`), voluntary deductibles, part-category depreciation (50% plastic/rubber, 30% fiberglass, 0% glass, vehicle-age metal slabs), Zero-Depreciation & Consumables add-ons, 18% GST, and IDV capping.
- **No-Code Natural-Language Workflow Builder (`backend/claimpilot/workflows/compiler.py`)**: Admins compile plain-English policies into strictly validated, acyclic, versioned DAG specs with configurable thresholds, retries, parallel/sequential waves, and conditional branches.
- **Resilient Parallel DAG Orchestrator (`backend/claimpilot/workflows/engine.py`)**: Executes independent verification steps (`policy_check`, `doc_extraction`, `evidence`) concurrently via `ThreadPoolExecutor`, retries transient failures with exponential backoff, persists step-level execution history, and supports resuming from the failed step without re-running completed nodes.
- **Independent Maker-Checker Governance (`backend/claimpilot/agents/tools.py`)**: Independently recomputes IRDAI settlement math, checks duplicate photo SHA-256 hashes across claims, detects prompt-injection attempts, verifies threshold routing, and outputs `PASS`, `FLAG`, or `BLOCK`. AI never auto-disburses payouts; only authorized `HANDLER` (up to authority limit) or `ADMIN` users can approve or reject.
- **Security & Idempotency (`backend/claimpilot/security/`)**: PBKDF2-SHA256 salted password hashing, HMAC-SHA256 JWTs, RBAC enforced prior to schema validation, prompt-injection sanitization, strict file magic-byte + extension validation, and `Idempotency-Key` support on claim creation.

## Quick Start (Local)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=backend python -m claimpilot.main
```
Open `http://localhost:8000` in your browser.

## Demo Credentials
| Role | Email | Password |
|---|---|---|
| Customer (EN) | `arjun.mehta@example.in` | `Customer@123` |
| Customer (HI) | `meera.iyer@example.in` | `Customer@123` |
| Claims Handler | `priya.sharma@claimpilot.in` | `Handler@123` |
| Admin | `vikram.rao@claimpilot.in` | `Admin@123` |

## Running Tests
```bash
PYTHONPATH=backend pytest -v
```

## Docker Deployment
```bash
docker compose up --build
```
