# ClaimPilot — Indian Motor Insurance Claims Workflow Demo

ClaimPilot is a demonstration of a motor-claim workflow: customers submit claims and documents, automated checks produce a provisional estimate and routing recommendation, and authorized staff make the final decision. It uses sample data and simplified rules; it is not a production insurer system or a certified IRDAI calculation service.

## Key Capabilities
- **Provisional settlement calculator (`backend/claimpilot/domain/irdai_rules.py`)**: Uses decimal arithmetic and sample coverage, deductible, depreciation, GST, and IDV rules to produce an estimate for demonstration.
- **Workflow builder (`backend/claimpilot/workflows/compiler.py`)**: Adjusts a preset DAG using a limited set of recognized plain-English phrases, validates its dependencies, and saves versioned workflows. It does not generate arbitrary workflows from unrestricted descriptions.
- **Workflow engine (`backend/claimpilot/workflows/engine.py`)**: Runs independent steps concurrently, retries transient failures, records run history, and supports resuming completed steps.
- **Human review and audit (`backend/claimpilot/agents/tools.py`)**: Runs deterministic policy, document-completeness, evidence-hash, and checker rules. The software provides recommendations and escalation signals; authorized staff make final claim decisions.
- **Demo security controls (`backend/claimpilot/security/`)**: Includes password hashing, token authentication, role checks, upload validation, prompt sanitization, and idempotency support. These controls do not by themselves establish production readiness.

## Demo Upload Documents
The `sample_upload_docs/` folder contains a fictional, internally consistent upload pack for the seeded Arjun Mehta demo account. Each document is prominently marked **DEMO / NOT VALID** and must not be used as real identity, vehicle, police, insurance, or repair evidence.

Upload each file using its matching document type. The repair-estimate demo recognizes the amount from its filename, `04_demo_repair_estimate_INR49560.pdf`; keep that filename intact when testing estimate extraction. The damage-photo file is a synthetic illustration, not a photograph of a real vehicle.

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
