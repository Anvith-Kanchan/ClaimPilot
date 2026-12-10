-- Durable worker jobs and document intelligence metadata.
CREATE TABLE IF NOT EXISTS workflow_jobs (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    run_id TEXT NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
    workflow_id TEXT NOT NULL REFERENCES workflows(id),
    status TEXT NOT NULL CHECK (status IN ('QUEUED', 'CLAIMED', 'RUNNING', 'RETRY_SCHEDULED', 'COMPLETED', 'DEAD_LETTER')),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    lease_owner TEXT,
    lease_expires_at TEXT,
    payload_json TEXT NOT NULL DEFAULT '{}',
    last_error TEXT,
    trace_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_workflow_jobs_status_created ON workflow_jobs(status, created_at);
CREATE INDEX IF NOT EXISTS idx_workflow_jobs_lease ON workflow_jobs(status, lease_expires_at);
ALTER TABLE claim_documents ADD COLUMN phash TEXT;
ALTER TABLE claim_documents ADD COLUMN ocr_provider TEXT;
ALTER TABLE claim_documents ADD COLUMN vision_analysis_json TEXT;
