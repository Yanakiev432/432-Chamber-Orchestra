-- PostgreSQL target contract; apply via a separately approved database migration.
-- Do not infer net receipts from campaign member counts.
CREATE SCHEMA IF NOT EXISTS revenue_432;
CREATE TABLE IF NOT EXISTS revenue_432.patreon_campaign_daily (
 campaign_id text NOT NULL CHECK (campaign_id = '332838'),
 day date NOT NULL,
 observed_at timestamptz NOT NULL,
 patron_count integer NOT NULL CHECK (patron_count >= 0),
 source text NOT NULL CHECK (source = 'patreon_api_v2'),
 PRIMARY KEY(campaign_id, day)
);
