BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.applicant_public_evidence(
 snapshot_id text PRIMARY KEY REFERENCES gfi_432.snapshot(id),
 source_key text NOT NULL, url text NOT NULL CHECK(url LIKE 'https://%'),
 checked_on date NOT NULL, kind text NOT NULL CHECK(kind IN ('self_reported_legal_identity','self_reported_artistic_profile','independent_history','independent_historical_announcement')),
 claim text NOT NULL);
CREATE OR REPLACE VIEW gfi_432.applicant_evidence_snapshot AS
 SELECT kind,count(*) AS records,max(checked_on) AS last_checked
 FROM gfi_432.applicant_public_evidence GROUP BY kind;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
