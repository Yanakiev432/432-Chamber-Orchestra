-- F06 append-only settlement decisions. Exact one-to-one, same currency.
-- A payout and receipt may each have one chain. Reassignment requires explicit revoke.
-- Pre-review migration only; database owner still controls DDL. Separate roles pending.
BEGIN;
LOCK TABLE revenue_432.settlement_match IN ACCESS EXCLUSIVE MODE;
DO $guard$
BEGIN
 IF EXISTS (SELECT 1 FROM revenue_432.settlement_match) THEN
   RAISE EXCEPTION 'Existing settlement decisions require reviewed migration';
 END IF;
END $guard$;
CREATE TABLE revenue_432.settlement_review_event (
 event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 previous_payout_event_id bigint,
 previous_receipt_event_id bigint,
 source text NOT NULL,
 payout_ref_sha256 text NOT NULL,
 rail text NOT NULL,
 receipt_ref_sha256 text NOT NULL,
 currency text NOT NULL,
 amount numeric NOT NULL CHECK(amount>0 AND amount<10000000000000000::numeric AND scale(amount)<=2),
 action text NOT NULL CHECK(action IN ('approve','revoke')),
 review_ref_sha256 text NOT NULL CHECK(review_ref_sha256 ~ '^[0-9a-f]{64}$'),
 reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(event_id,source,payout_ref_sha256),
 UNIQUE(event_id,rail,receipt_ref_sha256),
 UNIQUE(previous_payout_event_id),
 UNIQUE(previous_receipt_event_id),
 CHECK(previous_payout_event_id IS NULL OR previous_payout_event_id<event_id),
 CHECK(previous_receipt_event_id IS NULL OR previous_receipt_event_id<event_id),
 FOREIGN KEY(previous_payout_event_id,source,payout_ref_sha256)
   REFERENCES revenue_432.settlement_review_event(event_id,source,payout_ref_sha256),
 FOREIGN KEY(previous_receipt_event_id,rail,receipt_ref_sha256)
   REFERENCES revenue_432.settlement_review_event(event_id,rail,receipt_ref_sha256),
 FOREIGN KEY(source,payout_ref_sha256,currency,amount)
   REFERENCES revenue_432.payout_claim(source,payout_ref_sha256,currency,amount),
 FOREIGN KEY(rail,receipt_ref_sha256,currency,amount)
   REFERENCES revenue_432.receipt_observation(rail,receipt_ref_sha256,currency,amount)
);
CREATE UNIQUE INDEX settlement_review_payout_root
 ON revenue_432.settlement_review_event(source,payout_ref_sha256) WHERE previous_payout_event_id IS NULL;
CREATE UNIQUE INDEX settlement_review_receipt_root
 ON revenue_432.settlement_review_event(rail,receipt_ref_sha256) WHERE previous_receipt_event_id IS NULL;
CREATE FUNCTION revenue_432.validate_settlement_review_event() RETURNS trigger
 LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $body$
DECLARE prior_payout revenue_432.settlement_review_event%ROWTYPE;
DECLARE prior_receipt revenue_432.settlement_review_event%ROWTYPE;
BEGIN
 NEW.reviewed_at:=clock_timestamp();
 IF NEW.previous_payout_event_id IS NOT NULL THEN
  SELECT * INTO STRICT prior_payout FROM revenue_432.settlement_review_event
   WHERE event_id=NEW.previous_payout_event_id AND source=NEW.source
    AND payout_ref_sha256=NEW.payout_ref_sha256;
 END IF;
 IF NEW.previous_receipt_event_id IS NOT NULL THEN
  SELECT * INTO STRICT prior_receipt FROM revenue_432.settlement_review_event
   WHERE event_id=NEW.previous_receipt_event_id AND rail=NEW.rail
    AND receipt_ref_sha256=NEW.receipt_ref_sha256;
 END IF;
 IF NEW.action='approve' THEN
  IF (NEW.previous_payout_event_id IS NOT NULL AND prior_payout.action<>'revoke')
   OR (NEW.previous_receipt_event_id IS NOT NULL AND prior_receipt.action<>'revoke') THEN
   RAISE EXCEPTION 'APPROVAL_REQUIRES_RELEASED_PAYOUT_AND_RECEIPT';
  END IF;
 ELSE
  IF NEW.previous_payout_event_id IS NULL OR NEW.previous_receipt_event_id IS NULL
   OR NEW.previous_payout_event_id<>NEW.previous_receipt_event_id
   OR prior_payout.action<>'approve'
   OR (prior_payout.rail,prior_payout.receipt_ref_sha256,prior_payout.currency,prior_payout.amount)
      IS DISTINCT FROM (NEW.rail,NEW.receipt_ref_sha256,NEW.currency,NEW.amount) THEN
   RAISE EXCEPTION 'REVOKE_REQUIRES_SAME_ACTIVE_APPROVAL';
  END IF;
 END IF;
 RETURN NEW;
END $body$;
CREATE TRIGGER validate_settlement_review_event BEFORE INSERT ON revenue_432.settlement_review_event
 FOR EACH ROW EXECUTE FUNCTION revenue_432.validate_settlement_review_event();
CREATE TRIGGER settlement_review_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON revenue_432.settlement_review_event
 FOR EACH STATEMENT EXECUTE FUNCTION revenue_432.reject_review_mutation();
CREATE TRIGGER legacy_settlement_disabled BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON revenue_432.settlement_match
 FOR EACH STATEMENT EXECUTE FUNCTION revenue_432.reject_review_mutation();
CREATE OR REPLACE VIEW revenue_432.reviewed_settlement_monthly AS
 SELECT m.source,m.rail,date_trunc('month',r.credited_date::timestamp)::date AS credited_month,
        m.currency,count(*) AS matched_receipts,sum(m.amount) AS matched_amount,
        CASE m.rail WHEN 'bank' THEN 'reviewed_bank_statement_match'
                    ELSE 'reviewed_paypal_statement_match_not_bank' END AS evidence_state
 FROM revenue_432.settlement_review_event m
 JOIN revenue_432.receipt_observation r USING(rail,receipt_ref_sha256,currency,amount)
 WHERE m.action='approve'
  AND NOT EXISTS (SELECT 1 FROM revenue_432.settlement_review_event c WHERE c.previous_payout_event_id=m.event_id)
  AND NOT EXISTS (SELECT 1 FROM revenue_432.settlement_review_event c WHERE c.previous_receipt_event_id=m.event_id)
 GROUP BY m.source,m.rail,date_trunc('month',r.credited_date::timestamp)::date,m.currency;
REVOKE ALL ON revenue_432.settlement_review_event,revenue_432.reviewed_settlement_monthly FROM PUBLIC;
REVOKE ALL ON FUNCTION revenue_432.validate_settlement_review_event() FROM PUBLIC;
REVOKE ALL ON SEQUENCE revenue_432.settlement_review_event_event_id_seq FROM PUBLIC;
COMMIT;
