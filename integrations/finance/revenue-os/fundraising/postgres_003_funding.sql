-- Additive GFI 0.3 funding evidence projection, after postgres_002_sources.sql.
BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.funding_peer(
 org_id text PRIMARY KEY, name text NOT NULL, peer_kind text NOT NULL, source_url text NOT NULL);
CREATE TABLE IF NOT EXISTS gfi_432.funding_peer_alias(
 org_id text NOT NULL REFERENCES gfi_432.funding_peer(org_id), alias_id text NOT NULL,
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id),
 PRIMARY KEY(org_id,alias_id,snapshot_id), CHECK(org_id<>alias_id));
CREATE TABLE IF NOT EXISTS gfi_432.grant_observation(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 source_system text NOT NULL, external_id text NOT NULL, content_sha256 text NOT NULL CHECK(content_sha256 ~ '^[0-9a-f]{64}$'),
 funder_id text NOT NULL, funder_name text NOT NULL, recipient_id text NOT NULL REFERENCES gfi_432.funding_peer(org_id),
 recipient_name text NOT NULL, raw_funder_id text NOT NULL, raw_recipient_id text NOT NULL,
 award_date date NOT NULL, currency text NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
 amount_awarded numeric NOT NULL CHECK(amount_awarded>=0 AND amount_awarded<1e18 AND scale(amount_awarded)<=6),
 amount_disbursed numeric CHECK(amount_disbursed>=0 AND amount_disbursed<1e18 AND scale(amount_disbursed)<=6),
 title text NOT NULL, publisher_id text NOT NULL, license_url text NOT NULL, source_url text NOT NULL,
 PRIMARY KEY(snapshot_id,row_number), UNIQUE(snapshot_id,source_system,external_id));
CREATE INDEX IF NOT EXISTS grant_external ON gfi_432.grant_observation(source_system,external_id);
CREATE INDEX IF NOT EXISTS grant_funder ON gfi_432.grant_observation(funder_id,award_date);
CREATE TABLE IF NOT EXISTS gfi_432.grant_screening(
 funder_id text NOT NULL, scope text NOT NULL, checked_on date NOT NULL, expires_on date NOT NULL,
 decision text NOT NULL CHECK(decision IN ('closed','ineligible','unknown')),
 source_url text NOT NULL, reason text NOT NULL,
 PRIMARY KEY(funder_id,scope,checked_on), CHECK(expires_on>=checked_on));
CREATE OR REPLACE VIEW gfi_432.grant_conflict AS SELECT source_system,external_id
 FROM gfi_432.grant_observation GROUP BY source_system,external_id HAVING count(DISTINCT content_sha256)>1
 UNION SELECT source_system,external_id FROM gfi_432.grant_observation g WHERE EXISTS(
 SELECT 1 FROM gfi_432.grant_observation h WHERE h.source_system=g.source_system AND rtrim(h.external_id)=rtrim(g.external_id) AND h.external_id<>g.external_id);
CREATE OR REPLACE VIEW gfi_432.grant_unique AS SELECT g.* FROM gfi_432.grant_observation g
 WHERE NOT EXISTS(SELECT 1 FROM gfi_432.grant_conflict x WHERE x.source_system=g.source_system AND x.external_id=g.external_id)
 AND NOT EXISTS(SELECT 1 FROM gfi_432.grant_observation h WHERE h.source_system=g.source_system AND h.external_id=g.external_id
 AND (h.snapshot_id COLLATE "C"<g.snapshot_id COLLATE "C" OR (h.snapshot_id=g.snapshot_id AND h.row_number<g.row_number)));
CREATE OR REPLACE VIEW gfi_432.funding_snapshot AS SELECT
 (SELECT count(*) FROM gfi_432.funding_peer) AS peers,
 (SELECT count(*) FROM gfi_432.funding_peer_alias) AS alias_evidence,
 (SELECT count(*) FROM gfi_432.grant_observation) AS observations,
 (SELECT count(*) FROM gfi_432.grant_unique) AS distinct_awards,
 (SELECT count(*) FROM gfi_432.grant_conflict) AS conflict_keys,
 (SELECT count(DISTINCT funder_id) FROM gfi_432.grant_unique) AS funders,
 (SELECT count(*) FROM gfi_432.grant_unique WHERE amount_disbursed IS NOT NULL) AS disbursement_reported,
 (SELECT count(*) FROM gfi_432.grant_screening) AS screenings;
CREATE OR REPLACE VIEW gfi_432.funding_awarded_totals AS
 SELECT currency,count(*) AS grants,sum(amount_awarded) AS reported_awarded
 FROM gfi_432.grant_unique GROUP BY currency;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
