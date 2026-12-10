-- Persist specialist routing, SIU escalations and compliance annotations.
ALTER TABLE claims ADD COLUMN priority TEXT NOT NULL DEFAULT 'NORMAL';
CREATE TABLE IF NOT EXISTS claim_escalations (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    escalation_type TEXT NOT NULL,
    priority TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN',
    trace_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_claim_escalations_claim ON claim_escalations(claim_id, created_at);
CREATE TABLE IF NOT EXISTS claim_assignments (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    queue TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING_ASSIGNMENT',
    assigned_to TEXT,
    trace_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_claim_assignments_claim ON claim_assignments(claim_id, created_at);
CREATE TABLE IF NOT EXISTS claim_compliance_notes (
    id TEXT PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    reference TEXT NOT NULL,
    category TEXT NOT NULL,
    note TEXT NOT NULL,
    trace_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_claim_compliance_notes_claim ON claim_compliance_notes(claim_id, created_at);
