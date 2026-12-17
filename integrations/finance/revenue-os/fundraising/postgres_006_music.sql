BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.music_support_observation(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 funder text NOT NULL, recipient text NOT NULL, location_raw text, project_title text,
 support_kind text NOT NULL, reported_award_usd numeric CHECK(reported_award_usd>=0 AND scale(reported_award_usd)<=2),
 source_url text NOT NULL, PRIMARY KEY(snapshot_id,row_number));
CREATE TABLE IF NOT EXISTS gfi_432.music_archive_receipt(
 snapshot_id text PRIMARY KEY REFERENCES gfi_432.snapshot(id), stats_json jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS gfi_432.funding_route_review(
 route_id text NOT NULL, checked_on date NOT NULL, expires_on date NOT NULL,
 programme text NOT NULL, call_state text NOT NULL CHECK(call_state IN ('announced','watch','closed')),
 deadline text, scope text NOT NULL, decision text NOT NULL CHECK(decision IN ('conditional','ineligible','unknown')),
 missing_conditions text NOT NULL, source_url text NOT NULL, PRIMARY KEY(route_id,checked_on), CHECK(expires_on>=checked_on));
CREATE OR REPLACE VIEW gfi_432.music_snapshot AS
 SELECT funder,count(*) AS records,count(reported_award_usd) AS known_awards,sum(reported_award_usd) AS reported_awards_usd
 FROM gfi_432.music_support_observation GROUP BY funder;
CREATE OR REPLACE VIEW gfi_432.funding_route_snapshot AS
 SELECT route_id,programme,deadline,scope,missing_conditions,source_url,checked_on,expires_on,
 CASE WHEN deadline IS NOT NULL AND deadline::timestamptz<now() THEN 'closed' ELSE call_state END AS call_state,
 CASE WHEN expires_on<CURRENT_DATE THEN 'unknown' ELSE decision END AS decision,false AS qualified
 FROM gfi_432.funding_route_review r WHERE checked_on<=CURRENT_DATE AND NOT EXISTS
 (SELECT 1 FROM gfi_432.funding_route_review n WHERE n.route_id=r.route_id AND n.checked_on<=CURRENT_DATE AND n.checked_on>r.checked_on);
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
