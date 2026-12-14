PRAGMA foreign_keys=ON;
-- OSM candidates are separately identifiable; do not export enriched data without license review.
CREATE TABLE IF NOT EXISTS import_run (
 id INTEGER PRIMARY KEY,
 source_url TEXT NOT NULL, scope TEXT NOT NULL, retrieved_at TEXT NOT NULL,
 source_sha256 TEXT NOT NULL CHECK(length(source_sha256)=64),
 attribution TEXT NOT NULL, license TEXT NOT NULL,
 UNIQUE(source_url,scope,source_sha256)
);
CREATE TABLE IF NOT EXISTS venue_candidate (
 osm_type TEXT NOT NULL CHECK(osm_type IN ('node','way','relation')),
 osm_id INTEGER NOT NULL CHECK(osm_id>0),
 name TEXT, category TEXT NOT NULL, denomination TEXT,
 latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90),
 longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180),
 address TEXT, postal_code TEXT, locality_label TEXT, website TEXT,
 operator_label TEXT, municipality_ags TEXT,
 source_run INTEGER NOT NULL REFERENCES import_run(id),
 PRIMARY KEY(osm_type,osm_id)
);
CREATE TABLE IF NOT EXISTS organization (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
 country TEXT NOT NULL, locality TEXT, official_url TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS opportunity (
 id TEXT PRIMARY KEY, organization_id TEXT NOT NULL REFERENCES organization(id),
 venue_label TEXT, country TEXT NOT NULL, locality TEXT,
 application_url TEXT, evidence_url TEXT NOT NULL,
 observed_date TEXT NOT NULL, evidence_level TEXT NOT NULL CHECK(evidence_level IN
 ('directory_only','official_policy','official_application','official_concert_activity','official_agency')),
 qualification TEXT NOT NULL,
 fee_eur TEXT, fee_direction TEXT CHECK(fee_direction IN ('payable_by_artist','payable_to_artist','unknown')),
 contact_channel TEXT NOT NULL,
 consent_status TEXT NOT NULL DEFAULT 'not_established',
 booking_status TEXT NOT NULL DEFAULT 'research_only'
);
-- A physical building is not the same as a promoter; confirmed identity only.
CREATE TABLE IF NOT EXISTS venue_organization (
 osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL, organization_id TEXT NOT NULL REFERENCES organization(id),
 relationship TEXT NOT NULL, evidence_url TEXT NOT NULL,
 PRIMARY KEY(osm_type,osm_id,organization_id,relationship),
 FOREIGN KEY(osm_type,osm_id) REFERENCES venue_candidate(osm_type,osm_id)
);
CREATE INDEX IF NOT EXISTS venue_location ON venue_candidate(locality_label,postal_code);
CREATE INDEX IF NOT EXISTS venue_category ON venue_candidate(category,denomination);

-- Separate research classification from confirmed contractual or GEMA status.
CREATE TABLE IF NOT EXISTS artistic_profile (
 opportunity_id TEXT PRIMARY KEY REFERENCES opportunity(id),
 artistic_fit TEXT NOT NULL CHECK(artistic_fit IN ('classical_instrumental','sacred_program_review','peer_model_only','unverified')),
 admission_model TEXT NOT NULL CHECK(admission_model IN ('unknown','ticket_receipts','voluntary_collection','free_admission_unknown_funding')),
 evidence_url TEXT NOT NULL,
 observed_date TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS artistic_fit_idx ON artistic_profile(artistic_fit);
