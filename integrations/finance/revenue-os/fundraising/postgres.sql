-- Additive staging schema for the existing Revenue OS PostgreSQL 18 database.
-- Do not apply to a live database until the F04 production gate is approved.
BEGIN;
CREATE SCHEMA IF NOT EXISTS gfi_432;
REVOKE ALL ON SCHEMA gfi_432 FROM PUBLIC;
CREATE TABLE IF NOT EXISTS gfi_432.snapshot(
 id text PRIMARY KEY, source text NOT NULL, sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'),
 imported_at timestamptz NOT NULL, row_count integer NOT NULL CHECK(row_count>=0),
 UNIQUE(source,sha256), CHECK(id=source||':'||sha256));
CREATE TABLE IF NOT EXISTS gfi_432.entity(
 jurisdiction text NOT NULL, scheme text NOT NULL, identifier text NOT NULL,
 PRIMARY KEY(jurisdiction,scheme,identifier), CHECK(length(identifier) BETWEEN 1 AND 100),
 CHECK(scheme<>'EIK' OR (jurisdiction='BG' AND identifier ~ '^[0-9]{9}$')),
 CHECK(scheme<>'LEI' OR (jurisdiction='GLOBAL' AND identifier ~ '^[A-Z0-9]{18}[0-9]{2}$')),
 CHECK(scheme<>'EIN' OR (jurisdiction='US' AND identifier ~ '^[0-9]{9}$')));
CREATE TABLE IF NOT EXISTS gfi_432.observation(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 jurisdiction text, scheme text, identifier text, raw_identifier text,
 name text, sector text, city text, source_updated text, revenue_raw text,
 profit_raw text, employees integer CHECK(employees>=0), financial_period text, currency text,
 state text NOT NULL CHECK(state IN ('candidate','invalid_identifier','source_error','missing_name')),
 reason text, PRIMARY KEY(snapshot_id,row_number),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier) MATCH FULL,
 CHECK((state='candidate' AND identifier IS NOT NULL AND name IS NOT NULL) OR
       (state<>'candidate' AND identifier IS NULL)));
CREATE INDEX IF NOT EXISTS observation_entity ON gfi_432.observation(jurisdiction,scheme,identifier);
CREATE TABLE IF NOT EXISTS gfi_432.legacy_rank(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 list_kind text NOT NULL CHECK(list_kind IN ('top250','batch50')), raw_identifier text, identifier text,
 rank integer CHECK(rank>=0), state text NOT NULL CHECK(state IN ('historical_matched','unmatched')),
 PRIMARY KEY(snapshot_id,row_number), CHECK((identifier IS NOT NULL)=(state='historical_matched')));
CREATE TABLE IF NOT EXISTS gfi_432.international_detail(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 jurisdiction text NOT NULL, scheme text NOT NULL, identifier text NOT NULL, name text NOT NULL,
 country text NOT NULL CHECK(country ~ '^[A-Z]{2}$'), local_jurisdiction text, local_registry text,
 local_identifier text, entity_status text, registry_status text, source_as_of text, source_url text NOT NULL,
 PRIMARY KEY(snapshot_id,row_number),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier));
CREATE TABLE IF NOT EXISTS gfi_432.source_link(
 link_snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), bg_snapshot_id text NOT NULL,
 bg_row_number integer NOT NULL, input_id text NOT NULL, input_eik text, source_url text NOT NULL,
 PRIMARY KEY(link_snapshot_id,input_id),
 FOREIGN KEY(bg_snapshot_id,bg_row_number) REFERENCES gfi_432.observation(snapshot_id,row_number));
CREATE TABLE IF NOT EXISTS gfi_432.donor_signal(
 id text PRIMARY KEY, organization text NOT NULL, country text NOT NULL, kind text NOT NULL,
 claim text NOT NULL, url text NOT NULL, published date NOT NULL, observed date NOT NULL,
 identity_state text NOT NULL DEFAULT 'unresolved' CHECK(identity_state IN ('unresolved','reviewed')),
 CHECK(observed>=published));
CREATE TABLE IF NOT EXISTS gfi_432.programme(
 id text PRIMARY KEY, organization text NOT NULL, scope text NOT NULL, kind text NOT NULL, url text NOT NULL,
 observed date NOT NULL, deadline text, status text NOT NULL CHECK(status IN ('announced','closed','watch')),
 eligibility text NOT NULL CHECK(eligibility IN ('unknown','ineligible','verified')), condition text NOT NULL);
CREATE TABLE IF NOT EXISTS gfi_432.funding_evidence(
 id text PRIMARY KEY, jurisdiction text NOT NULL, scheme text NOT NULL, identifier text NOT NULL,
 source_url text NOT NULL, observed_at timestamptz NOT NULL, claim_type text NOT NULL, claim text NOT NULL,
 review_state text NOT NULL CHECK(review_state IN ('unreviewed','verified','rejected')),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier));
CREATE TABLE IF NOT EXISTS gfi_432.opportunity(
 id text PRIMARY KEY, jurisdiction text NOT NULL, scheme text NOT NULL, identifier text NOT NULL,
 kind text NOT NULL, source_url text NOT NULL, observed_at timestamptz NOT NULL, deadline text,
 currency text CHECK(currency ~ '^[A-Z]{3}$'), amount numeric(24,6),
 eligibility text NOT NULL CHECK(eligibility IN ('unknown','ineligible','verified')),
 status text NOT NULL CHECK(status IN ('research','qualified','closed')),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier),
 CHECK(status<>'qualified' OR eligibility='verified'), CHECK((amount IS NULL)=(currency IS NULL)));
-- Cross-scheme identities are explicit reviewed claims, never name-only merges.
CREATE TABLE IF NOT EXISTS gfi_432.identity_link(
 a_jurisdiction text NOT NULL, a_scheme text NOT NULL, a_identifier text NOT NULL,
 b_jurisdiction text NOT NULL, b_scheme text NOT NULL, b_identifier text NOT NULL,
 evidence_id text NOT NULL REFERENCES gfi_432.funding_evidence(id),
 review_state text NOT NULL CHECK(review_state IN ('unreviewed','verified','rejected')),
 PRIMARY KEY(a_jurisdiction,a_scheme,a_identifier,b_jurisdiction,b_scheme,b_identifier),
 FOREIGN KEY(a_jurisdiction,a_scheme,a_identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier),
 FOREIGN KEY(b_jurisdiction,b_scheme,b_identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier),
 CHECK((a_jurisdiction,a_scheme,a_identifier)<(b_jurisdiction,b_scheme,b_identifier)));
-- Reviewed financial evidence requires explicit period and currency; old source raw fields remain unverified.
CREATE TABLE IF NOT EXISTS gfi_432.financial_fact(
 evidence_id text NOT NULL REFERENCES gfi_432.funding_evidence(id), metric text NOT NULL
 CHECK(metric IN ('revenue','profit','assets','cash','operating_cash_flow','donations')),
 period_end date NOT NULL, currency text NOT NULL CHECK(currency ~ '^[A-Z]{3}$'),
 amount numeric(24,6) NOT NULL, PRIMARY KEY(evidence_id,metric,period_end,currency));
CREATE OR REPLACE VIEW gfi_432.research_snapshot AS SELECT
 (SELECT count(*) FROM gfi_432.entity) AS identifiers,
 (SELECT count(*) FROM gfi_432.observation) AS bg_observations,
 (SELECT count(*) FROM gfi_432.international_detail) AS international_observations,
 (SELECT count(*) FROM gfi_432.donor_signal) AS donor_signals,
 (SELECT count(*) FROM gfi_432.programme) AS programme_records,
 (SELECT count(*) FROM gfi_432.programme WHERE eligibility='verified') AS verified_eligibility,
 (SELECT count(*) FROM gfi_432.opportunity WHERE status='qualified') AS qualified_opportunities;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
