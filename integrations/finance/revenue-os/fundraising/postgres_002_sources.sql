-- Additive GFI 0.2 source projections, after postgres.sql.
BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.gleif_bg_batch(
 id text PRIMARY KEY CHECK(id ~ '^[0-9a-f]{64}$'),
 source_as_of text NOT NULL, raw_count integer NOT NULL CHECK(raw_count>0),
 projected_count integer NOT NULL CHECK(projected_count BETWEEN 0 AND raw_count),
 authority_sha256 text NOT NULL CHECK(authority_sha256 ~ '^[0-9a-f]{64}$'));
CREATE TABLE IF NOT EXISTS gfi_432.gleif_bg_page(
 batch_id text NOT NULL REFERENCES gfi_432.gleif_bg_batch(id),
 page_number integer NOT NULL CHECK(page_number>0),
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id),
 PRIMARY KEY(batch_id,page_number));
CREATE TABLE IF NOT EXISTS gfi_432.identity_candidate(
 batch_id text NOT NULL REFERENCES gfi_432.gleif_bg_batch(id),
 snapshot_id text NOT NULL, row_number integer NOT NULL,
 bg_jurisdiction text NOT NULL DEFAULT 'BG' CHECK(bg_jurisdiction='BG'),
 bg_scheme text NOT NULL DEFAULT 'EIK' CHECK(bg_scheme='EIK'), eik text NOT NULL,
 lei_jurisdiction text NOT NULL DEFAULT 'GLOBAL' CHECK(lei_jurisdiction='GLOBAL'),
 lei_scheme text NOT NULL DEFAULT 'LEI' CHECK(lei_scheme='LEI'), lei text NOT NULL,
 state text NOT NULL CHECK(state IN ('review_required','conflicting_lei')),
 PRIMARY KEY(batch_id,eik,lei),
 FOREIGN KEY(snapshot_id,row_number) REFERENCES gfi_432.international_detail(snapshot_id,row_number),
 FOREIGN KEY(bg_jurisdiction,bg_scheme,eik) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier),
 FOREIGN KEY(lei_jurisdiction,lei_scheme,lei) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier));
CREATE TABLE IF NOT EXISTS gfi_432.irs_bmf_candidate(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 jurisdiction text NOT NULL CHECK(jurisdiction='US'), scheme text NOT NULL CHECK(scheme='EIN'),
 identifier text NOT NULL, organization text NOT NULL, filing_region text NOT NULL,
 ntee text NOT NULL, candidate_kind text NOT NULL CHECK(candidate_kind IN
 ('grantmaker_discovery','arts_fundraising_discovery','music_partner_discovery')),
 foundation_code text, status_code text, tax_period_raw text,
 assets_raw text, income_raw text, revenue_raw text,
 source_url text NOT NULL, source_modified text,
 PRIMARY KEY(snapshot_id,row_number),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier));
CREATE TABLE IF NOT EXISTS gfi_432.gleif_relationship(
 batch_id text NOT NULL, eik text NOT NULL, child_lei text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('direct','ultimate')),
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id),
 result_state text NOT NULL CHECK(result_state IN ('reported_relationship','reporting_exception')),
 parent_lei text, relationship_status text, registration_status text,
 corroboration text, exception_reason text, valid_from text, valid_to text,
 source_as_of text NOT NULL, source_url text NOT NULL, source_record_id text NOT NULL,
 parent_jurisdiction text GENERATED ALWAYS AS (CASE WHEN parent_lei IS NULL THEN NULL ELSE 'GLOBAL'::text END) STORED,
 parent_scheme text GENERATED ALWAYS AS (CASE WHEN parent_lei IS NULL THEN NULL ELSE 'LEI'::text END) STORED,
 PRIMARY KEY(batch_id,eik,child_lei,kind),
 FOREIGN KEY(batch_id,eik,child_lei) REFERENCES gfi_432.identity_candidate(batch_id,eik,lei),
 FOREIGN KEY(parent_jurisdiction,parent_scheme,parent_lei) REFERENCES gfi_432.entity(jurisdiction,scheme,identifier) MATCH FULL,
 CHECK((result_state='reported_relationship' AND parent_lei IS NOT NULL AND exception_reason IS NULL)
 OR (result_state='reporting_exception' AND parent_lei IS NULL AND exception_reason IS NOT NULL)),
 CHECK(parent_lei IS NULL OR parent_lei<>child_lei));
CREATE OR REPLACE VIEW gfi_432.discovery_snapshot AS SELECT
 (SELECT count(*) FROM gfi_432.gleif_bg_batch) AS full_bg_batches,
 (SELECT count(*) FROM gfi_432.identity_candidate) AS identity_candidates,
 (SELECT count(*) FROM gfi_432.irs_bmf_candidate) AS irs_candidates,
 (SELECT count(*) FROM gfi_432.gleif_relationship) AS parent_observations,
 (SELECT count(*) FROM gfi_432.gleif_relationship WHERE result_state='reported_relationship') AS reported_relationships,
 (SELECT count(*) FROM gfi_432.identity_link WHERE review_state='verified') AS verified_identity_links;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
