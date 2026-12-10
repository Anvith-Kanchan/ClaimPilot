-- ClaimPilot Initial Relational Schema (PostgreSQL 15+ & SQLite 3.35+ compatible)
-- All monetary amounts are stored as exact string-encoded decimals.
-- All audit events are append-only.

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('CUSTOMER', 'HANDLER', 'ADMIN')),
    preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'hi')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    id TEXT PRIMARY KEY,
    policy_number TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL REFERENCES users(id),
    vehicle_reg_no TEXT NOT NULL,
    vehicle_make TEXT NOT NULL,
    vehicle_model TEXT NOT NULL,
    vehicle_year INTEGER NOT NULL,
    engine_cc INTEGER NOT NULL,
    chassis_no TEXT NOT NULL,
    coverage_type TEXT NOT NULL CHECK (coverage_type IN ('COMPREHENSIVE', 'THIRD_PARTY_ONLY')),
    idv_amount TEXT NOT NULL,
    zero_dep_addon INTEGER NOT NULL DEFAULT 0,
    consumables_addon INTEGER NOT NULL DEFAULT 0,
    voluntary_deductible TEXT NOT NULL DEFAULT '0.00',
    ncb_percent INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'EXPIRED', 'CANCELLED')),
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workflows (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    description_nl TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0,
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    UNIQUE(name, version)
);

CREATE TABLE IF NOT EXISTS claims (
    id TEXT PRIMARY KEY,
    claim_number TEXT NOT NULL UNIQUE,
    policy_id TEXT NOT NULL REFERENCES policies(id),
    customer_id TEXT NOT NULL REFERENCES users(id),
    assigned_handler_id TEXT REFERENCES users(id),
    language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'hi')),
    status TEXT NOT NULL CHECK (status IN (
        'DRAFT', 'SUBMITTED', 'PROCESSING', 'DOCS_REQUIRED', 'AWAITING_DOCUMENTS',
        'AWAITING_REVIEW', 'HIGH_VALUE_REVIEW', 'INELIGIBLE', 'FAILED', 'APPROVED', 'REJECTED'
    )),
    incident_date TEXT NOT NULL,
    incident_location TEXT NOT NULL,
    incident_description TEXT NOT NULL,
    incident_type TEXT NOT NULL DEFAULT 'collision',
    damaged_zones_json TEXT NOT NULL DEFAULT '[]',
    third_party_involved INTEGER NOT NULL DEFAULT 0,
    drivable INTEGER NOT NULL DEFAULT 1,
    required_docs_json TEXT NOT NULL DEFAULT '[]',
    missing_docs_json TEXT NOT NULL DEFAULT '[]',
    follow_up_questions_json TEXT NOT NULL DEFAULT '[]',
    intake_summary_json TEXT,
    assessment_json TEXT,
    settlement_breakdown_json TEXT,
    checker_report_json TEXT,
    estimated_settlement TEXT,
    decision_reason TEXT,
    decided_by TEXT REFERENCES users(id),
    decided_at TEXT,
    workflow_id TEXT REFERENCES workflows(id),
    workflow_version INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claim_messages (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    sender_role TEXT NOT NULL CHECK (sender_role IN ('CUSTOMER', 'AGENT', 'SYSTEM', 'HANDLER')),
    language TEXT NOT NULL DEFAULT 'en',
    content TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claim_documents (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL CHECK (doc_type IN (
        'DAMAGE_PHOTO', 'VEHICLE_PHOTO', 'RC', 'DRIVING_LICENSE', 'DRIVING_LICENCE',
        'FIR', 'REPAIR_ESTIMATE', 'REPAIR_INVOICE', 'POLICY_COPY'
    )),
    original_filename TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    sha256_hash TEXT NOT NULL,
    damage_zone TEXT,
    extracted_data_json TEXT NOT NULL DEFAULT '{}',
    confidence_score REAL NOT NULL DEFAULT 0.0,
    validation_status TEXT NOT NULL DEFAULT 'PENDING' CHECK (validation_status IN ('PENDING', 'VERIFIED', 'FLAGGED', 'REJECTED')),
    uploaded_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workflow_runs (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    workflow_id TEXT NOT NULL REFERENCES workflows(id),
    workflow_version INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'PAUSED')),
    context_json TEXT NOT NULL DEFAULT '{}',
    current_step_id TEXT,
    error_message TEXT,
    trace_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS workflow_step_runs (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
    step_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'RUNNING', 'COMPLETED', 'SUCCEEDED', 'FAILED', 'SKIPPED')),
    input_json TEXT NOT NULL DEFAULT '{}',
    output_json TEXT NOT NULL DEFAULT '{}',
    confidence_score REAL,
    error_message TEXT,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    claim_id TEXT REFERENCES claims(id) ON DELETE CASCADE,
    actor_id TEXT,
    actor_role TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    trace_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id),
    language TEXT NOT NULL DEFAULT 'en',
    channel TEXT NOT NULL DEFAULT 'IN_APP',
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    idempotency_key TEXT NOT NULL,
    user_id TEXT NOT NULL,
    request_path TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (idempotency_key, user_id, request_path)
);

CREATE INDEX IF NOT EXISTS idx_policies_user_id ON policies(user_id);
CREATE INDEX IF NOT EXISTS idx_claims_customer_id ON claims(customer_id);
CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(status);
CREATE INDEX IF NOT EXISTS idx_claims_handler ON claims(assigned_handler_id);
CREATE INDEX IF NOT EXISTS idx_claim_docs_claim_id ON claim_documents(claim_id);
CREATE INDEX IF NOT EXISTS idx_claim_docs_hash ON claim_documents(claim_id, sha256_hash);
CREATE INDEX IF NOT EXISTS idx_claim_docs_sha256 ON claim_documents(sha256_hash);
CREATE INDEX IF NOT EXISTS idx_workflow_runs_claim_id ON workflow_runs(claim_id);
CREATE INDEX IF NOT EXISTS idx_workflow_step_runs_run_id ON workflow_step_runs(run_id);
CREATE INDEX IF NOT EXISTS idx_audit_events_claim_id ON audit_events(claim_id);
