-- F06 append-only review history for reported observations, before first review.
-- Does not change settlement review; owner can still alter DDL. Separate roles required.
BEGIN;
LOCK TABLE revenue_432.reviewed_observation IN ACCESS EXCLUSIVE MODE;
DO $guard$
BEGIN
 IF EXISTS (SELECT 1 FROM revenue_432.reviewed_observation) THEN
   RAISE EXCEPTION 'Existing decisions require reviewed migration';
 END IF;
END $guard$;
CREATE TABLE revenue_432.observation_review_event (
 event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 previous_event_id bigint,
 source text NOT NULL,
 period date NOT NULL,
 currency text NOT NULL,
 metric text NOT NULL,
 report_sha256 text NOT NULL,
 action text NOT NULL CHECK(action IN ('approve','revoke')),
 review_ref_sha256 text NOT NULL CHECK(review_ref_sha256 ~ '^[0-9a-f]{64}$'),
 reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(event_id,source,period,currency,metric),
 UNIQUE(previous_event_id),
 CHECK(previous_event_id IS NULL OR previous_event_id < event_id),
 FOREIGN KEY(previous_event_id,source,period,currency,metric)
   REFERENCES revenue_432.observation_review_event(event_id,source,period,currency,metric),
 FOREIGN KEY(source,report_sha256,period,currency,metric)
   REFERENCES revenue_432.reported_observation(source,report_sha256,period,currency,metric)
);
CREATE UNIQUE INDEX observation_review_single_root
 ON revenue_432.observation_review_event(source,period,currency,metric)
 WHERE previous_event_id IS NULL;
CREATE FUNCTION revenue_432.validate_observation_review_event() RETURNS trigger
 LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $body$
DECLARE prior revenue_432.observation_review_event%ROWTYPE;
BEGIN
 -- Server-controlled timestamp; ordering follows predecessor links.
 NEW.reviewed_at := clock_timestamp();
 IF NEW.previous_event_id IS NULL THEN
   IF NEW.action <> 'approve' THEN RAISE EXCEPTION 'FIRST_REVIEW_MUST_APPROVE'; END IF;
 ELSE
   SELECT * INTO STRICT prior FROM revenue_432.observation_review_event
     WHERE event_id=NEW.previous_event_id AND source=NEW.source
       AND period=NEW.period AND currency=NEW.currency AND metric=NEW.metric;
   IF NEW.action='revoke' AND (prior.action<>'approve' OR prior.report_sha256<>NEW.report_sha256) THEN
      RAISE EXCEPTION 'REVOKE_REQUIRES_CURRENT_APPROVAL';
   ELSIF NEW.action='approve' AND prior.action='approve' AND prior.report_sha256=NEW.report_sha256 THEN
      RAISE EXCEPTION 'REPEATED_APPROVAL';
   END IF;
 END IF;
 RETURN NEW;
END $body$;
CREATE TRIGGER validate_observation_review_event
 BEFORE INSERT ON revenue_432.observation_review_event
 FOR EACH ROW EXECUTE FUNCTION revenue_432.validate_observation_review_event();
CREATE FUNCTION revenue_432.reject_review_mutation() RETURNS trigger
 LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $body$
BEGIN RAISE EXCEPTION 'REVIEW_HISTORY_APPEND_ONLY'; END $body$;
CREATE TRIGGER observation_review_immutable
 BEFORE UPDATE OR DELETE OR TRUNCATE ON revenue_432.observation_review_event
 FOR EACH STATEMENT EXECUTE FUNCTION revenue_432.reject_review_mutation();
-- Preserve the empty legacy relation for old diagnostic clients; no new legacy rows.
CREATE TRIGGER legacy_review_disabled
 BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON revenue_432.reviewed_observation
 FOR EACH STATEMENT EXECUTE FUNCTION revenue_432.reject_review_mutation();
CREATE OR REPLACE VIEW revenue_432.reviewed_reported_metrics AS
 SELECT o.source,o.period,o.currency,o.metric,o.amount,o.calendar,o.report_sha256,
        e.reviewed_at,'reported_reviewed_not_bank_verified'::text AS evidence_state
 FROM revenue_432.observation_review_event e
 JOIN revenue_432.reported_observation o USING(source,report_sha256,period,currency,metric)
 WHERE e.action='approve' AND NOT EXISTS (
   SELECT 1 FROM revenue_432.observation_review_event child WHERE child.previous_event_id=e.event_id
 );
REVOKE ALL ON revenue_432.observation_review_event,revenue_432.reviewed_reported_metrics FROM PUBLIC;
REVOKE ALL ON FUNCTION revenue_432.validate_observation_review_event(),revenue_432.reject_review_mutation() FROM PUBLIC;
REVOKE ALL ON SEQUENCE revenue_432.observation_review_event_event_id_seq FROM PUBLIC;
COMMIT;
