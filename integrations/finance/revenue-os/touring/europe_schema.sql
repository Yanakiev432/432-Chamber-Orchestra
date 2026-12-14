-- European extension, additive to existing Touring & Booking SQLite staging.
-- Production PostgreSQL/PostGIS migration remains a separate gate.
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS etbs_country (
 code TEXT PRIMARY KEY, name TEXT NOT NULL, scope_note TEXT NOT NULL DEFAULT '',
 code_scheme TEXT NOT NULL DEFAULT 'ISO3166-1-alpha2',
 CHECK(length(code)=2)
);
CREATE TABLE IF NOT EXISTS etbs_source (
 id TEXT PRIMARY KEY, source_kind TEXT NOT NULL, locator TEXT NOT NULL,
 observed_at TEXT NOT NULL, edition TEXT, license_status TEXT NOT NULL,
 sha256 TEXT CHECK(sha256 IS NULL OR length(sha256)=64)
);
-- Country-native administrative units and statistical NUTS units are distinct.
-- Parent links are within country and scheme. Stable identifiers are not names.
CREATE TABLE IF NOT EXISTS etbs_geo_unit (
 id TEXT PRIMARY KEY, country_code TEXT NOT NULL REFERENCES etbs_country(code),
 scheme TEXT NOT NULL, external_id TEXT NOT NULL, native_level TEXT NOT NULL,
 native_name TEXT NOT NULL, parent_id TEXT,
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 valid_from TEXT, valid_until TEXT,
 UNIQUE(country_code,scheme,id),
 UNIQUE(country_code,scheme,external_id,source_id),
 FOREIGN KEY(country_code,scheme,parent_id) REFERENCES etbs_geo_unit(country_code,scheme,id),
 CHECK(parent_id IS NULL OR parent_id<>id)
);
CREATE TABLE IF NOT EXISTS etbs_geo_crosswalk (
 native_unit_id TEXT NOT NULL REFERENCES etbs_geo_unit(id),
 statistical_unit_id TEXT NOT NULL REFERENCES etbs_geo_unit(id),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(native_unit_id,statistical_unit_id,source_id)
);
CREATE TABLE IF NOT EXISTS etbs_venue (
 id TEXT PRIMARY KEY, country_code TEXT NOT NULL REFERENCES etbs_country(code),
 native_name TEXT NOT NULL, category TEXT NOT NULL, address TEXT,
 geo_unit_id TEXT REFERENCES etbs_geo_unit(id), locality_label TEXT,
 latitude REAL CHECK(latitude BETWEEN -90 AND 90),
 longitude REAL CHECK(longitude BETWEEN -180 AND 180),
 capacity INTEGER CHECK(capacity>0), denomination TEXT,
 stage_width_m REAL CHECK(stage_width_m>0), stage_depth_m REAL CHECK(stage_depth_m>0),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 evidence_state TEXT NOT NULL CHECK(evidence_state IN ('legacy_unverified','discovery','official_verified')),
 CHECK((latitude IS NULL)=(longitude IS NULL))
);
CREATE TABLE IF NOT EXISTS etbs_venue_org (
 venue_id TEXT NOT NULL REFERENCES etbs_venue(id),
 org_id TEXT NOT NULL REFERENCES organization(id), role TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(venue_id,org_id,role,source_id)
);
CREATE TABLE IF NOT EXISTS etbs_legacy_ref (
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 table_name TEXT NOT NULL, original_id TEXT NOT NULL,
 entity_kind TEXT NOT NULL, new_id TEXT NOT NULL,
 PRIMARY KEY(source_id,table_name,original_id)
);
CREATE TABLE IF NOT EXISTS etbs_media (
 id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES etbs_source(id),
 legacy_table TEXT, legacy_id TEXT, legacy_field TEXT, storage_path TEXT NOT NULL,
 sha256 TEXT NOT NULL CHECK(length(sha256)=64),
 rights_status TEXT NOT NULL DEFAULT 'unreviewed'
);
CREATE TABLE IF NOT EXISTS etbs_tour (
 id TEXT PRIMARY KEY, name TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','planning','contracted','completed','cancelled')),
 start_date TEXT, end_date TEXT,
 CHECK(end_date IS NULL OR start_date IS NULL OR end_date>=start_date)
);
CREATE TABLE IF NOT EXISTS etbs_program (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, duration_seconds INTEGER CHECK(duration_seconds>0),
 artistic_category TEXT NOT NULL DEFAULT 'classical_concert_music'
);
CREATE TABLE IF NOT EXISTS etbs_stop (
 id TEXT PRIMARY KEY, tour_id TEXT NOT NULL REFERENCES etbs_tour(id),
 sequence_no INTEGER NOT NULL CHECK(sequence_no>0),
 venue_id TEXT REFERENCES etbs_venue(id),
 opportunity_id TEXT REFERENCES opportunity(id),
 program_id TEXT REFERENCES etbs_program(id),
 local_start TEXT, timezone_iana TEXT,
 state TEXT NOT NULL DEFAULT 'candidate' CHECK(state IN ('candidate','inquiry','offer','contracted','performed','cancelled')),
 agreement_source_id TEXT REFERENCES etbs_source(id),
 UNIQUE(tour_id,sequence_no), UNIQUE(tour_id,id),
 CHECK(state NOT IN ('contracted','performed') OR (agreement_source_id IS NOT NULL AND venue_id IS NOT NULL AND local_start IS NOT NULL AND timezone_iana IS NOT NULL))
);
-- Monetary values are integer minor units, with explicit ISO currency and evidence state.
-- Never sum across currencies without a separately verified conversion.
CREATE TABLE IF NOT EXISTS etbs_cash_item (
 id TEXT PRIMARY KEY, tour_id TEXT NOT NULL REFERENCES etbs_tour(id),
 stop_id TEXT, direction TEXT NOT NULL CHECK(direction IN ('income','expense')),
 category TEXT NOT NULL, currency TEXT NOT NULL CHECK(length(currency)=3 AND currency=upper(currency)),
 amount_minor INTEGER NOT NULL CHECK(typeof(amount_minor)='integer' AND amount_minor>=0),
 state TEXT NOT NULL CHECK(state IN ('estimate','offer','contracted','settled')),
 source_id TEXT REFERENCES etbs_source(id),
 FOREIGN KEY(tour_id,stop_id) REFERENCES etbs_stop(tour_id,id),
 CHECK(state IN ('estimate','offer') OR source_id IS NOT NULL)
);
CREATE VIEW IF NOT EXISTS etbs_cash_by_currency AS
 SELECT tour_id,currency,state,direction,sum(amount_minor) AS total_minor
 FROM etbs_cash_item GROUP BY tour_id,currency,state,direction;
CREATE INDEX IF NOT EXISTS etbs_geo_parent_idx ON etbs_geo_unit(parent_id);
CREATE INDEX IF NOT EXISTS etbs_venue_country_idx ON etbs_venue(country_code,geo_unit_id);

CREATE TRIGGER IF NOT EXISTS etbs_geo_cycle_insert BEFORE INSERT ON etbs_geo_unit
WHEN NEW.parent_id IS NOT NULL
BEGIN
 SELECT RAISE(ABORT,'geo cycle') WHERE EXISTS(
 WITH RECURSIVE ancestors(id) AS (
 SELECT NEW.parent_id UNION SELECT g.parent_id FROM etbs_geo_unit g JOIN ancestors a ON g.id=a.id WHERE g.parent_id IS NOT NULL
 ) SELECT 1 FROM ancestors WHERE id=NEW.id);
END;
CREATE TRIGGER IF NOT EXISTS etbs_geo_cycle_update BEFORE UPDATE OF parent_id ON etbs_geo_unit
WHEN NEW.parent_id IS NOT NULL
BEGIN
 SELECT RAISE(ABORT,'geo cycle') WHERE EXISTS(
 WITH RECURSIVE ancestors(id) AS (
 SELECT NEW.parent_id UNION SELECT g.parent_id FROM etbs_geo_unit g JOIN ancestors a ON g.id=a.id WHERE g.parent_id IS NOT NULL
 ) SELECT 1 FROM ancestors WHERE id=NEW.id);
END;
CREATE TRIGGER IF NOT EXISTS etbs_venue_geo_insert BEFORE INSERT ON etbs_venue
WHEN NEW.geo_unit_id IS NOT NULL
BEGIN
 SELECT RAISE(ABORT,'venue country mismatch') WHERE NOT EXISTS(SELECT 1 FROM etbs_geo_unit WHERE id=NEW.geo_unit_id AND country_code=NEW.country_code);
END;
CREATE TRIGGER IF NOT EXISTS etbs_venue_geo_update BEFORE UPDATE OF geo_unit_id,country_code ON etbs_venue
WHEN NEW.geo_unit_id IS NOT NULL
BEGIN
 SELECT RAISE(ABORT,'venue country mismatch') WHERE NOT EXISTS(SELECT 1 FROM etbs_geo_unit WHERE id=NEW.geo_unit_id AND country_code=NEW.country_code);
END;
