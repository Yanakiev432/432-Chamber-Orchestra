-- One-time owner/admin action. Read before executing.
-- Run as postgres ONLY against revenue_432. Creates NOLOGIN privilege groups,
-- not service identities, passwords, memberships, or access to other databases.
BEGIN;
DO $guard$
BEGIN
 IF current_database()<>'revenue_432' OR current_user<>'postgres' THEN
   RAISE EXCEPTION 'EXPECTED_POSTGRES_ON_REVENUE_432';
 END IF;
 IF (SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database())<>'ivan'
   OR to_regclass('revenue_432.observation_review_event') IS NULL
   OR to_regclass('revenue_432.settlement_review_event') IS NULL THEN
   RAISE EXCEPTION 'EXPECTED_DEDICATED_SCHEMA';
 END IF;
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname IN
  ('revenue_432_import','revenue_432_evidence','revenue_432_review','revenue_432_read')) THEN
   RAISE EXCEPTION 'ROLE_EXISTS_REVIEW_BEFORE_RETRY';
 END IF;
END $guard$;
CREATE ROLE revenue_432_import NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE revenue_432_evidence NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE revenue_432_review NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE revenue_432_read NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE revenue_432 TO revenue_432_import,revenue_432_evidence,revenue_432_review,revenue_432_read;
GRANT TEMPORARY ON DATABASE revenue_432 TO revenue_432_import;
GRANT USAGE ON SCHEMA revenue_432 TO revenue_432_import,revenue_432_evidence,revenue_432_review,revenue_432_read;
GRANT SELECT,INSERT ON revenue_432.source_report,revenue_432.reported_observation TO revenue_432_import;
GRANT SELECT,INSERT ON revenue_432.settlement_evidence,revenue_432.payout_claim,revenue_432.receipt_observation TO revenue_432_evidence;
GRANT SELECT ON revenue_432.source_report,revenue_432.reported_observation,
 revenue_432.settlement_evidence,revenue_432.payout_claim,revenue_432.receipt_observation,
 revenue_432.observation_review_event,revenue_432.settlement_review_event TO revenue_432_review;
GRANT INSERT(previous_event_id,source,period,currency,metric,report_sha256,action,review_ref_sha256)
 ON revenue_432.observation_review_event TO revenue_432_review;
GRANT INSERT(previous_payout_event_id,previous_receipt_event_id,source,payout_ref_sha256,rail,receipt_ref_sha256,currency,amount,action,review_ref_sha256)
 ON revenue_432.settlement_review_event TO revenue_432_review;
GRANT USAGE ON SEQUENCE revenue_432.observation_review_event_event_id_seq,revenue_432.settlement_review_event_event_id_seq TO revenue_432_review;
GRANT SELECT ON revenue_432.reviewed_reported_metrics,revenue_432.reviewed_settlement_monthly TO revenue_432_read,revenue_432_review;
-- No role memberships, no DDL privilege, no UPDATE/DELETE/TRUNCATE/MAINTAIN.
COMMIT;
SELECT 'REVENUE_432_ROLE_GROUPS_CREATED' AS status;
