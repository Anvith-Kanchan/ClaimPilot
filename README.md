# ClaimPilot — AI-Assisted Motor Insurance Claims Orchestration

ClaimPilot is a working **motor-insurance claims workflow demo** for the Indian context. It connects a bilingual customer FNOL journey, deterministic claim-processing tools, a constrained workflow compiler and executor, and a human claims-handler workbench.

> **Scope and honesty:** this repository demonstrates the core workflow and governance ideas. It is not a production insurer system, does not connect to live insurer policy/garage/surveyor systems, and is not a certified IRDAI calculation service. Its AI-like agents are currently predominantly deterministic/rule-based helpers; unrestricted LLM document extraction and a durable distributed worker system are not implemented.

## What is implemented

- **Customer application:** English/Hindi interface, customer registration/login, motor claim submission, incident description, document uploads, chat-style follow-ups, claim status, missing-document indicators and provisional settlement breakdown.
- **Operations dashboard:** customer/handler/admin roles, claim queue and details, handler assignment, review decisions with reasons, notifications, audit history, and retry/resume controls.
- **Claims processing tools:** bounded intake, policy verification, document completeness/extraction helpers, evidence checks, preliminary assessment, routing, customer notification and an independent checker. These are controlled tools—not autonomous claim approval or payout agents.
- **Constrained workflow builder:** administrators can describe supported workflow adjustments in plain language. The compiler starts from a predefined workflow DAG, interprets recognized options (such as amount thresholds, retry counts and sequential/parallel mode), validates dependencies and stores versioned workflows. It does **not** translate arbitrary natural language into arbitrary tools or executable code.
- **Workflow execution:** dependency-aware steps, parallel verification waves, bounded retries with backoff, error/fallback handling, execution history and resumable completed steps.
- **Financial governance:** Decimal-based provisional estimates, deterministic sample policy/coverage rules, escalation thresholds, checker gates and human-only final approve/reject decisions.
- **Security and observability foundations:** password hashing, signed access tokens, role checks, customer-to-claim ownership checks, upload size/type signature validation, prompt sanitization, idempotency keys, audit events, trace IDs, JSON logs and in-process Prometheus-compatible metrics.
- **Engineering artefacts:** relational schema/migration, Docker Compose configuration, fictional sample upload pack and unit/API/security/workflow tests.

## Requirement coverage

The matrix describes the repository's current demo implementation—not a claim of production certification.

| Requirement | Current status | Notes |
|---|---|---|
| Responsive customer web app | **Implemented (demo)** | Single-page web UI; verify target-device accessibility and usability before release. |
| Natural-language incident description | **Implemented (rule-assisted)** | Intake helper; not a general-purpose conversational LLM agent. |
| Upload RC, licence, photos, FIR, invoices | **Implemented (demo)** | Upload validation and storage exist; sample repair estimate extraction relies on a documented filename convention. |
| Missing-document detection | **Implemented** | Required-document checks and customer-facing prompts. |
| Follow-up questions and bilingual support | **Implemented (limited)** | English/Hindi and scripted/rule-driven responses; not full language-model dialogue. |
| Live claim progress | **Partially implemented** | Status is available through the application; no push/WebSocket event stream is configured. |
| Settlement estimate and breakdown | **Implemented (provisional demo)** | Decimal arithmetic and sample rules; requires insurer/legal actuarial validation before real use. |
| Intake/document/policy/evidence/assessment/routing/communication/checker tools | **Implemented (controlled tools)** | Predominantly deterministic tools. Document/image understanding is not a general production OCR/computer-vision service. |
| AI confidence scores and structured outputs | **Partially implemented** | Typed schemas and confidence fields exist; scores are not evidence of calibrated model confidence. |
| No autonomous final approval/payment | **Implemented** | Final decisions require authorized human action; elevated cases and checker blocks have governance gates. |
| Natural-language workflow builder | **Partially implemented** | Recognized phrases adjust a predefined DAG; not unrestricted workflow synthesis. |
| Conditional, sequential and parallel execution | **Partially implemented** | Supported through a bounded workflow specification and compiler. Arbitrary branch/graph authoring is not available. |
| Predefined tools and no arbitrary code execution | **Implemented** | Workflow steps reference a controlled tool registry and validated schemas. |
| Retries, failure handling, history and versioning | **Implemented (single-process demo)** | Workflow engine records runs and supports retries/resume; durable distributed execution is not configured. |
| Operations queue, assignment, decisions and event history | **Implemented (demo)** | Role-controlled handler/admin functionality and audit events. |
| REST API and layered architecture | **Implemented (demo)** | Werkzeug WSGI API and modular domain/service/infrastructure layout. |
| PostgreSQL | **Not the default runtime** | Database layer contains PostgreSQL support paths, but default configuration and Docker demo use SQLite. PostgreSQL deployment and migration tests remain necessary. |
| Redis and background workers | **Not implemented** | Redis URL is only a configuration hook; no Redis client, queue, Celery/RQ worker or durable job broker is wired into execution. |
| Authentication, RBAC and data isolation | **Implemented (baseline)** | Role and customer ownership checks exist; production hardening, tenant threat-model review and external security testing remain necessary. |
| Structured logs, metrics and tracing | **Partially implemented** | Structured logs, trace IDs and in-process metrics exist; no distributed tracing backend or central metrics/log pipeline is configured. |
| Unit, integration and API tests | **Implemented (test suite present)** | Tests cover API lifecycle, financial rules, security, bilingual helpers and workflow execution. They have not yet been verified by a configured GitHub Actions CI run. |

## Architecture at a glance

```text
Customer (English / Hindi)
        |
        v
Customer FNOL + Documents + Claim Chat
        |
        v
REST API / Authentication / RBAC
        |
        v
Claim Service ---- PostgreSQL-ready DB abstraction / SQLite demo
        |
        v
Controlled claim tools
  | policy | documents | evidence | estimate | checker |
        |
        v
Validated workflow DAG
  | dependencies | parallel steps | retries | resume |
        |
        v
Routing and customer updates
        |
        v
Human claims handler / admin decision
        |
        v
Append-only-style audit events + claim history
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the current component boundaries and governance invariants.

## Demo documents

`sample_upload_docs/` contains a fictional, internally consistent sample upload pack for the seeded demo accounts. Every document is marked **DEMO / NOT VALID**. Do not use these files as real identity, vehicle, police, insurance or repair evidence.

For the current repair-estimate demo, the parser recognizes the amount from the filename `04_demo_repair_estimate_INR49560.pdf`; retain that filename for the scripted demonstration. The damage-photo file is a synthetic illustration, not a real vehicle photograph.

## Quick start

Requires Python 3.10 or newer.

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
PYTHONPATH=backend python -m claimpilot.main
```

Open [http://localhost:8000](http://localhost:8000).

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Customer (English) | `arjun.mehta@example.in` | `Customer@123` |
| Customer (Hindi) | `meera.iyer@example.in` | `Customer@123` |
| Claims Handler | `priya.sharma@claimpilot.in` | `Handler@123` |
| Admin | `vikram.rao@claimpilot.in` | `Admin@123` |

These are seeded demo credentials. Do not reuse them or expose them in a deployed environment. Disable demo seeding and configure unique secrets before any non-demo deployment.

## Tests

```bash
PYTHONPATH=backend pytest -v
```

Or install the development extra:

```bash
pip install -e ".[dev]"
pytest -v
```

A test suite is present, but this repository currently has no recorded GitHub Actions workflow runs. A passing local test run should not be inferred until it has actually been executed in the target environment.

## Docker

The current Compose file is a **single-service SQLite demo configuration**. It is not a PostgreSQL + Redis + worker deployment.

```bash
docker compose up --build
```

Review and replace all demo settings, especially the JWT secret and demo seeding, before exposing the service.

## Important gaps before production

1. Wire PostgreSQL as the deployment database and test migrations/transactions against a real PostgreSQL instance.
2. Add Redis plus a durable worker/queue; make workflow jobs idempotent, persistent, observable and safe across process restarts.
3. Replace scripted document extraction and filename-dependent estimate parsing with validated OCR/document AI and image-damage assessment services; retain evidence provenance and human confirmation.
4. Add authenticated push/poll updates, notification provider integration and external insurer/garage/surveyor adapters.
5. Harden deployment security: secret management, rate limiting, restrictive CORS, TLS/reverse-proxy configuration, upload malware scanning, retention controls, tenant isolation tests and independent security review.
6. Add CI (lint, type checks, unit/integration tests, PostgreSQL integration tests, dependency/security scanning and container build) and publish verified test results.
7. Validate policy wording, coverage rules, depreciation/tax treatment, settlement logic and customer disclosures with the insurer and qualified legal/compliance stakeholders. The current calculation is illustrative only.

## Project intent

ClaimPilot aims to demonstrate how a controlled workflow engine can coordinate deterministic claim rules, bounded AI-assisted tools and human decision-makers. Its central design principle is **automation with accountability**: automate repetitive processing and routing, but keep eligibility, exceptional cases and final financial decisions governed, explainable and auditable.
