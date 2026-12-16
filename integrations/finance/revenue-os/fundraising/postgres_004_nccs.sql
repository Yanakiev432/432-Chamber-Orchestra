-- Additive NCCS 2025 tax-year grant-paid observations; not 432 revenue.
BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.nccs_paid_grant(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), row_number integer NOT NULL CHECK(row_number>0),
 header_snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id),
 object_id text NOT NULL CHECK(object_id ~ '^OID-[0-9]{18}$'), table_id text NOT NULL,
 funder_ein text NOT NULL CHECK(funder_ein ~ '^[0-9]{9}$'), funder_name text NOT NULL,
 recipient_name text NOT NULL, recipient_country_raw text, purpose text,
 period_start date NOT NULL, period_end date NOT NULL CHECK(period_end>=period_start),
 reported_paid_usd numeric NOT NULL CHECK(reported_paid_usd>=0 AND reported_paid_usd<1e18 AND scale(reported_paid_usd)<=2),
 match_basis text NOT NULL CHECK(match_basis IN ('recipient_name','purpose_only')),
 filing_state text NOT NULL CHECK(filing_state IN ('single_full_return','review_required')),
 source_url text NOT NULL, PRIMARY KEY(snapshot_id,row_number));
CREATE INDEX IF NOT EXISTS nccs_paid_ein ON gfi_432.nccs_paid_grant(funder_ein);
CREATE INDEX IF NOT EXISTS nccs_paid_key ON gfi_432.nccs_paid_grant(snapshot_id,object_id,table_id);
CREATE TABLE IF NOT EXISTS gfi_432.nccs_import_receipt(
 snapshot_id text PRIMARY KEY REFERENCES gfi_432.snapshot(id),
 header_snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), stats_json jsonb NOT NULL);
CREATE OR REPLACE VIEW gfi_432.nccs_paid_reviewable AS
 SELECT g.* FROM gfi_432.nccs_paid_grant g WHERE filing_state='single_full_return'
 AND NOT EXISTS(SELECT 1 FROM gfi_432.nccs_paid_grant h WHERE h.snapshot_id=g.snapshot_id
 AND h.object_id=g.object_id AND h.table_id=g.table_id AND h.row_number<>g.row_number);
CREATE OR REPLACE VIEW gfi_432.nccs_snapshot AS
 SELECT snapshot_id,count(*) AS reviewable_rows,count(DISTINCT funder_ein) AS reviewable_funders
 FROM gfi_432.nccs_paid_reviewable GROUP BY snapshot_id;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
