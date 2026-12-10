DROP INDEX IF EXISTS idx_workflow_jobs_lease;
DROP INDEX IF EXISTS idx_workflow_jobs_status_created;
DROP TABLE IF EXISTS workflow_jobs;
ALTER TABLE claim_documents DROP COLUMN vision_analysis_json;
ALTER TABLE claim_documents DROP COLUMN ocr_provider;
ALTER TABLE claim_documents DROP COLUMN phash;
