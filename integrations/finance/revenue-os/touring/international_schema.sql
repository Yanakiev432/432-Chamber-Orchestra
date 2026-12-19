PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS itbs_market_profile (
 country_code TEXT PRIMARY KEY REFERENCES etbs_country(code),
 region TEXT NOT NULL, priority INTEGER NOT NULL CHECK(priority BETWEEN 0 AND 3),
 policy TEXT NOT NULL CHECK(policy IN ('standard','presecured','research_hold')),
 scope_note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS itbs_gate_evidence (
 tour_id TEXT NOT NULL REFERENCES etbs_tour(id),
 country_code TEXT NOT NULL REFERENCES etbs_country(code),
 gate TEXT NOT NULL CHECK(gate IN ('official_travel_review','legal_payment_review','signed_contract','guaranteed_financing','transport_return','accommodation','insurance','work_entry_permissions','emergency_fund')),
 state TEXT NOT NULL CHECK(state IN ('pending','verified','failed')),
 source_id TEXT REFERENCES etbs_source(id),
 reviewed_at TEXT, expires_at TEXT,
 PRIMARY KEY(tour_id,country_code,gate),
 CHECK(state!='verified' OR (source_id IS NOT NULL AND reviewed_at IS NOT NULL AND expires_at IS NOT NULL AND expires_at>=reviewed_at))
);
CREATE TABLE IF NOT EXISTS itbs_advisory_snapshot (
 country_code TEXT NOT NULL REFERENCES etbs_country(code),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 level INTEGER CHECK(level BETWEEN 1 AND 5),
 note TEXT NOT NULL,
 PRIMARY KEY(country_code,source_id)
);
