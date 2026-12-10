DROP INDEX IF EXISTS idx_claim_compliance_notes_claim;
DROP TABLE IF EXISTS claim_compliance_notes;
DROP INDEX IF EXISTS idx_claim_assignments_claim;
DROP TABLE IF EXISTS claim_assignments;
DROP INDEX IF EXISTS idx_claim_escalations_claim;
DROP TABLE IF EXISTS claim_escalations;
ALTER TABLE claims DROP COLUMN priority;
