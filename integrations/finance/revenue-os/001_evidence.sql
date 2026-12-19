-- STAGING CONTRACT ONLY: apply inside a dedicated database as a non-superuser owner.
-- PostgreSQL 18. No credentials, account changes, live source data, or cross-project DDL.
BEGIN;
CREATE SCHEMA IF NOT EXISTS revenue_432;
REVOKE ALL ON SCHEMA revenue_432 FROM PUBLIC;
CREATE TABLE IF NOT EXISTS revenue_432.source_report (
  source text NOT NULL CHECK (source IN ('patreon','bandcamp')),
  report_sha256 text NOT NULL CHECK (report_sha256 ~ '^[0-9a-f]{64}$'),
  received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  report_schema text NOT NULL CHECK (report_schema = '432-revenue-observations/1'),
  warning_count integer NOT NULL CHECK (warning_count >= 0),
  source_hashes jsonb NOT NULL CHECK (jsonb_typeof(source_hashes) = 'object'),
  PRIMARY KEY(source, report_sha256)
);
CREATE TABLE IF NOT EXISTS revenue_432.reported_observation (
  source text NOT NULL,
  report_sha256 text NOT NULL,
  period date NOT NULL CHECK (extract(day from period) = 1),
  currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
  metric text NOT NULL,
  amount numeric(18,2) NOT NULL,
  calendar text NOT NULL,
  PRIMARY KEY (source, report_sha256, period, currency, metric),
  FOREIGN KEY(source, report_sha256) REFERENCES revenue_432.source_report(source, report_sha256),
  CHECK (
    (source='patreon' AND calendar='America/Los_Angeles' AND metric IN
      ('gross_earnings','reported_net_earnings','finalized_earnings','withdrawals_gross','payout_fees','reported_payout_sent'))
    OR
    (source='bandcamp' AND calendar='UTC' AND metric IN
      ('gross_digital_sales_ex_tax','reported_sale_net_partial','reported_payout_received'))
  )
);
-- Only one manually reviewed revision can be selected per source/period/currency/metric.
-- No selected row is proof of bank settlement. Retain all original observations.
CREATE TABLE IF NOT EXISTS revenue_432.reviewed_observation (
  source text NOT NULL,
  period date NOT NULL,
  currency text NOT NULL,
  metric text NOT NULL,
  report_sha256 text NOT NULL,
  reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  review_reference text NOT NULL CHECK (length(review_reference) BETWEEN 1 AND 128),
  PRIMARY KEY (source,period,currency,metric),
  FOREIGN KEY(source,report_sha256,period,currency,metric)
    REFERENCES revenue_432.reported_observation(source,report_sha256,period,currency,metric)
);
CREATE OR REPLACE VIEW revenue_432.reviewed_reported_metrics AS
SELECT o.source,o.period,o.currency,o.metric,o.amount,o.calendar,o.report_sha256,
       r.reviewed_at, 'reported_reviewed_not_bank_verified'::text AS evidence_state
FROM revenue_432.reviewed_observation r
JOIN revenue_432.reported_observation o
  USING (source,report_sha256,period,currency,metric);
-- Deliberately no total-revenue view: platform reporting periods and currencies differ,
-- and cash receipts, earnings, fees and withdrawals must not be added together.
REVOKE ALL ON ALL TABLES IN SCHEMA revenue_432 FROM PUBLIC;
COMMIT;
