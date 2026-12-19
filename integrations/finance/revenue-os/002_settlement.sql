-- F04/F06 STAGING ONLY. Exact one-to-one same-currency reconciliation.
-- Apply after 001_evidence.sql as the dedicated non-superuser owner.
BEGIN;
CREATE TABLE IF NOT EXISTS revenue_432.settlement_evidence (
  evidence_sha256 text PRIMARY KEY CHECK (evidence_sha256 ~ '^[0-9a-f]{64}$'),
  evidence_kind text NOT NULL CHECK (evidence_kind IN
    ('patreon_payout_statement','bandcamp_payout_statement','bank_statement','paypal_statement')),
  verified_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  review_ref_sha256 text NOT NULL CHECK (review_ref_sha256 ~ '^[0-9a-f]{64}$'),
  UNIQUE(evidence_sha256,evidence_kind)
);
CREATE TABLE IF NOT EXISTS revenue_432.payout_claim (
  source text NOT NULL CHECK (source IN ('patreon','bandcamp')),
  payout_ref_sha256 text NOT NULL CHECK (payout_ref_sha256 ~ '^[0-9a-f]{64}$'),
  sent_date date NOT NULL CHECK (isfinite(sent_date)),
  currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
  amount numeric(18,2) NOT NULL CHECK (amount > 0 AND amount <> 'NaN'::numeric),
  evidence_sha256 text NOT NULL,
  evidence_kind text NOT NULL,
  PRIMARY KEY(source,payout_ref_sha256),
  UNIQUE(source,payout_ref_sha256,currency,amount),
  FOREIGN KEY(evidence_sha256,evidence_kind)
    REFERENCES revenue_432.settlement_evidence(evidence_sha256,evidence_kind),
  CHECK ((source='patreon' AND evidence_kind='patreon_payout_statement')
      OR (source='bandcamp' AND evidence_kind='bandcamp_payout_statement'))
);
CREATE TABLE IF NOT EXISTS revenue_432.receipt_observation (
  rail text NOT NULL CHECK (rail IN ('bank','paypal')),
  receipt_ref_sha256 text NOT NULL CHECK (receipt_ref_sha256 ~ '^[0-9a-f]{64}$'),
  credited_date date NOT NULL CHECK (isfinite(credited_date)),
  currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
  amount numeric(18,2) NOT NULL CHECK (amount > 0 AND amount <> 'NaN'::numeric),
  evidence_sha256 text NOT NULL,
  evidence_kind text NOT NULL,
  PRIMARY KEY(rail,receipt_ref_sha256),
  UNIQUE(rail,receipt_ref_sha256,currency,amount),
  FOREIGN KEY(evidence_sha256,evidence_kind)
    REFERENCES revenue_432.settlement_evidence(evidence_sha256,evidence_kind),
  CHECK ((rail='bank' AND evidence_kind='bank_statement')
      OR (rail='paypal' AND evidence_kind='paypal_statement'))
);
-- Explicit owner review. Equal amounts never automatically create a match.
CREATE TABLE IF NOT EXISTS revenue_432.settlement_match (
  source text NOT NULL,
  payout_ref_sha256 text NOT NULL,
  rail text NOT NULL,
  receipt_ref_sha256 text NOT NULL,
  currency text NOT NULL,
  amount numeric(18,2) NOT NULL,
  reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  review_ref_sha256 text NOT NULL CHECK (review_ref_sha256 ~ '^[0-9a-f]{64}$'),
  PRIMARY KEY(source,payout_ref_sha256),
  UNIQUE(rail,receipt_ref_sha256),
  FOREIGN KEY(source,payout_ref_sha256,currency,amount)
    REFERENCES revenue_432.payout_claim(source,payout_ref_sha256,currency,amount),
  FOREIGN KEY(rail,receipt_ref_sha256,currency,amount)
    REFERENCES revenue_432.receipt_observation(rail,receipt_ref_sha256,currency,amount)
);
-- PayPal receipt evidence is not bank receipt evidence.
-- Keep source, rail, receipt month, and currency distinct.
CREATE OR REPLACE VIEW revenue_432.reviewed_settlement_monthly AS
SELECT m.source,m.rail,date_trunc('month',r.credited_date::timestamp)::date AS credited_month,
       m.currency,count(*) AS matched_receipts,sum(m.amount) AS matched_amount,
       CASE m.rail WHEN 'bank' THEN 'reviewed_bank_statement_match'
                   ELSE 'reviewed_paypal_statement_match_not_bank' END AS evidence_state
FROM revenue_432.settlement_match m
JOIN revenue_432.receipt_observation r USING (rail,receipt_ref_sha256,currency,amount)
GROUP BY m.source,m.rail,date_trunc('month',r.credited_date::timestamp)::date,m.currency;
REVOKE ALL ON revenue_432.settlement_evidence,revenue_432.payout_claim,
  revenue_432.receipt_observation,revenue_432.settlement_match,
  revenue_432.reviewed_settlement_monthly FROM PUBLIC;
COMMIT;
