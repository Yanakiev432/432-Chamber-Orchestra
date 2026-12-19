-- F04/F06 pre-import hardening. Do not apply to a populated ledger:
-- values previously coerced to numeric(18,2) cannot be reconstructed by this migration.
BEGIN;
LOCK TABLE revenue_432.reported_observation,revenue_432.payout_claim,
  revenue_432.receipt_observation,revenue_432.settlement_match IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
 IF EXISTS (SELECT 1 FROM revenue_432.reported_observation)
 OR EXISTS (SELECT 1 FROM revenue_432.payout_claim)
 OR EXISTS (SELECT 1 FROM revenue_432.receipt_observation)
 OR EXISTS (SELECT 1 FROM revenue_432.settlement_match) THEN
   RAISE EXCEPTION 'Pre-import migration requires empty financial amount tables';
 END IF;
END $$;
DROP VIEW revenue_432.reviewed_reported_metrics;
DROP VIEW revenue_432.reviewed_settlement_monthly;
-- Removing the scale typmod prevents coercion before CHECK evaluation.
ALTER TABLE revenue_432.reported_observation ALTER COLUMN amount TYPE numeric;
ALTER TABLE revenue_432.payout_claim ALTER COLUMN amount TYPE numeric;
ALTER TABLE revenue_432.receipt_observation ALTER COLUMN amount TYPE numeric;
ALTER TABLE revenue_432.settlement_match ALTER COLUMN amount TYPE numeric;
ALTER TABLE revenue_432.reported_observation ADD CONSTRAINT reported_amount_exact
 CHECK (amount > -10000000000000000::numeric AND amount < 10000000000000000::numeric AND scale(amount) <= 2);
ALTER TABLE revenue_432.payout_claim ADD CONSTRAINT payout_amount_exact
 CHECK (amount > 0 AND amount < 10000000000000000::numeric AND scale(amount) <= 2);
ALTER TABLE revenue_432.receipt_observation ADD CONSTRAINT receipt_amount_exact
 CHECK (amount > 0 AND amount < 10000000000000000::numeric AND scale(amount) <= 2);
ALTER TABLE revenue_432.settlement_match ADD CONSTRAINT match_amount_exact
 CHECK (amount > 0 AND amount < 10000000000000000::numeric AND scale(amount) <= 2);
CREATE VIEW revenue_432.reviewed_reported_metrics AS
SELECT o.source,o.period,o.currency,o.metric,o.amount,o.calendar,o.report_sha256,
       r.reviewed_at, 'reported_reviewed_not_bank_verified'::text AS evidence_state
FROM revenue_432.reviewed_observation r
JOIN revenue_432.reported_observation o
  USING (source,report_sha256,period,currency,metric);
CREATE VIEW revenue_432.reviewed_settlement_monthly AS
SELECT m.source,m.rail,date_trunc('month',r.credited_date::timestamp)::date AS credited_month,
       m.currency,count(*) AS matched_receipts,sum(m.amount) AS matched_amount,
       CASE m.rail WHEN 'bank' THEN 'reviewed_bank_statement_match'
                   ELSE 'reviewed_paypal_statement_match_not_bank' END AS evidence_state
FROM revenue_432.settlement_match m
JOIN revenue_432.receipt_observation r USING (rail,receipt_ref_sha256,currency,amount)
GROUP BY m.source,m.rail,date_trunc('month',r.credited_date::timestamp)::date,m.currency;
REVOKE ALL ON revenue_432.reviewed_reported_metrics,revenue_432.reviewed_settlement_monthly FROM PUBLIC;
COMMIT;
