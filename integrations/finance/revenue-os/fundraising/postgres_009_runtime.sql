BEGIN;
CREATE OR REPLACE VIEW gfi_432.api_research_queue AS
SELECT l.raw_identifier AS eik,min(l.rank) AS historical_rank,
 (SELECT o.name FROM gfi_432.observation o WHERE o.identifier=l.identifier AND o.state='candidate'
 ORDER BY o.source_updated DESC NULLS LAST,o.row_number,o.snapshot_id COLLATE "C" LIMIT 1) AS name,
 'refresh_financials_identity_and_fit'::text AS action
 FROM gfi_432.legacy_rank l WHERE list_kind='batch50' AND state='historical_matched'
 GROUP BY l.raw_identifier,l.identifier;
CREATE OR REPLACE VIEW gfi_432.api_programmes AS
 SELECT id,organization,scope,kind,url,observed::text AS observed,deadline,status,eligibility,condition FROM gfi_432.programme;
CREATE OR REPLACE VIEW gfi_432.api_route_history AS
 SELECT route_id,checked_on::text AS checked_on,expires_on::text AS expires_on,programme,call_state,deadline,scope,decision,missing_conditions,source_url
 FROM gfi_432.funding_route_review;
CREATE OR REPLACE VIEW gfi_432.api_donor_signals AS
 SELECT id,organization,country,url,kind,published FROM gfi_432.donor_signal;
CREATE OR REPLACE VIEW gfi_432.api_us_crossborder AS
 WITH ranked AS (SELECT snapshot_id,row_number,funder_ein,funder_name,recipient_country_raw,source_url,
 count(*) OVER(PARTITION BY funder_ein) AS n,
 row_number() OVER(PARTITION BY funder_ein ORDER BY period_end DESC,row_number,snapshot_id COLLATE "C") AS pos
 FROM gfi_432.nccs_paid_reviewable WHERE recipient_country_raw IS NOT NULL AND trim(recipient_country_raw)<>'' AND upper(trim(recipient_country_raw)) NOT IN ('US','USA'))
 SELECT snapshot_id,row_number,funder_ein,funder_name,recipient_country_raw,source_url,n FROM ranked WHERE pos=1;
CREATE OR REPLACE VIEW gfi_432.api_eu_partners AS
 SELECT p.snapshot_id,p.project_id,p.title,p.call_year,p.source_url,p.match_basis,t.slot,t.name,t.country
 FROM gfi_432.ce_project p JOIN gfi_432.ce_participant t USING(snapshot_id,project_id)
 WHERE p.bg_participation=1 AND p.match_basis<>'bg_only' AND p.action='Cooperation projects'
 AND t.country IS NOT NULL AND t.name NOT LIKE 'CME %' AND t.name<>'Receiving International Partner';
CREATE OR REPLACE VIEW gfi_432.api_music_peers AS
 SELECT org_id,name,peer_kind,source_url FROM gfi_432.funding_peer;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
