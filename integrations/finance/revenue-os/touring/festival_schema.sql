PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS itbs_festival (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, country_code TEXT NOT NULL REFERENCES etbs_country(code),
 locality TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('festival','concert_series','regional_network')),
 artistic_fit TEXT NOT NULL CHECK(artistic_fit IN ('classical_instrumental','sacred_program_review','mixed_program_review')),
 organization_id TEXT REFERENCES organization(id), website TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 profile_note TEXT NOT NULL, artistic_director TEXT, booking_channel TEXT,
 access_model TEXT NOT NULL DEFAULT 'unknown' CHECK(access_model IN ('unknown','invitation','open_call','direct_proposal')),
 status TEXT NOT NULL DEFAULT 'research_only' CHECK(status IN ('research_only','qualified','inactive'))
);
CREATE TABLE IF NOT EXISTS itbs_festival_edition (
 festival_id TEXT NOT NULL REFERENCES itbs_festival(id), edition_key TEXT NOT NULL,
 year INTEGER NOT NULL CHECK(year>=1900),
 starts TEXT, ends TEXT, application_deadline TEXT,
 programme_url TEXT NOT NULL, source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(festival_id,edition_key),
 CHECK(starts IS NULL OR ends IS NULL OR starts<=ends)
);
CREATE TABLE IF NOT EXISTS itbs_festival_offer (
 id TEXT PRIMARY KEY, festival_id TEXT NOT NULL, edition_key TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('research','inquiry','offer','contracted','declined')),
 fee_minor INTEGER CHECK(typeof(fee_minor)='integer' AND fee_minor>=0), currency TEXT CHECK(length(currency)=3),
 agreement_source_id TEXT REFERENCES etbs_source(id),
 FOREIGN KEY(festival_id,edition_key) REFERENCES itbs_festival_edition(festival_id,edition_key),
 CHECK((fee_minor IS NULL)=(currency IS NULL)),
 CHECK(state!='contracted' OR agreement_source_id IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS itbs_festival_venue (
 festival_id TEXT NOT NULL, edition_key TEXT NOT NULL, venue_id TEXT NOT NULL REFERENCES etbs_venue(id),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(festival_id,edition_key,venue_id),
 FOREIGN KEY(festival_id,edition_key) REFERENCES itbs_festival_edition(festival_id,edition_key)
);
CREATE INDEX IF NOT EXISTS itbs_festival_country ON itbs_festival(country_code,artistic_fit);

CREATE TABLE IF NOT EXISTS itbs_festival_genre (
 festival_id TEXT NOT NULL REFERENCES itbs_festival(id),
 genre TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(festival_id,genre)
);

CREATE TABLE IF NOT EXISTS itbs_festival_approach (
 festival_id TEXT PRIMARY KEY REFERENCES itbs_festival(id),
 research_hypothesis TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','reviewed','approved')),
 owner_notes TEXT
);
