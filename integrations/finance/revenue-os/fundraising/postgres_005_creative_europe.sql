-- Additive Creative Europe project-level evidence. Never multiply award by partner.
BEGIN;
CREATE TABLE IF NOT EXISTS gfi_432.ce_project(
 snapshot_id text NOT NULL REFERENCES gfi_432.snapshot(id), project_id text NOT NULL,
 row_number integer NOT NULL CHECK(row_number>0), title text NOT NULL, strand text NOT NULL, action text,
 call_year integer, start_date date, end_date date, project_status text NOT NULL,
 indicative_award_eur numeric CHECK(indicative_award_eur>=0 AND scale(indicative_award_eur)<=2),
 match_basis text NOT NULL CHECK(match_basis IN ('title','summary','participant','bg_only')),
 bg_participation integer NOT NULL CHECK(bg_participation IN (0,1)), source_url text NOT NULL,
 PRIMARY KEY(snapshot_id,project_id),UNIQUE(snapshot_id,row_number),CHECK(end_date>=start_date));
CREATE TABLE IF NOT EXISTS gfi_432.ce_participant(
 snapshot_id text NOT NULL, project_id text NOT NULL, slot integer NOT NULL CHECK(slot>=0),
 name text NOT NULL, country text, organisation_type text,
 PRIMARY KEY(snapshot_id,project_id,slot),
 FOREIGN KEY(snapshot_id,project_id) REFERENCES gfi_432.ce_project(snapshot_id,project_id));
CREATE TABLE IF NOT EXISTS gfi_432.ce_receipt(
 snapshot_id text PRIMARY KEY REFERENCES gfi_432.snapshot(id), stats_json jsonb NOT NULL);
CREATE OR REPLACE VIEW gfi_432.ce_snapshot AS
 SELECT snapshot_id,count(*) AS projects,count(*) FILTER(WHERE match_basis<>'bg_only') AS music_matches,
 count(*) FILTER(WHERE bg_participation=1) AS bg_projects,
 count(*) FILTER(WHERE bg_participation=1 AND match_basis<>'bg_only') AS bg_music_matches,
 sum(indicative_award_eur) FILTER(WHERE match_basis<>'bg_only') AS music_indicative_project_awards_eur
 FROM gfi_432.ce_project GROUP BY snapshot_id;
REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC;
COMMIT;
