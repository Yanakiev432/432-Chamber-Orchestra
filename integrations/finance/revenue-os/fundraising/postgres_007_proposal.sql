BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.proposal_source_review(
 snapshot_id text PRIMARY KEY REFERENCES gfi_432.snapshot(id), source_key text NOT NULL,
 url text NOT NULL CHECK(url LIKE 'https://%'), checked_on date NOT NULL, claim text NOT NULL);
CREATE TABLE IF NOT EXISTS gfi_432.proposal_route_basis(
 route_id text NOT NULL, checked_on date NOT NULL, snapshot_id text NOT NULL REFERENCES gfi_432.proposal_source_review(snapshot_id),
 PRIMARY KEY(route_id,checked_on,snapshot_id),FOREIGN KEY(route_id,checked_on) REFERENCES gfi_432.funding_route_review(route_id,checked_on));
CREATE OR REPLACE VIEW gfi_432.proposal_review_snapshot AS
 SELECT r.route_id,r.checked_on,r.programme,r.call_state,r.decision,count(b.snapshot_id) AS source_observations
 FROM gfi_432.funding_route_review r JOIN gfi_432.proposal_route_basis b USING(route_id,checked_on)
 GROUP BY r.route_id,r.checked_on,r.programme,r.call_state,r.decision;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
