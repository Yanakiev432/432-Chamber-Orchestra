"""Add multi-artist, cross-border observations to the existing historical registry.

The original 2010–2020 German observations remain immutable. A unified view
combines them with the richer supplement without conflating artists or events.
No outreach, venue promotion, inference of fees or automatic identity merging.
"""
import argparse,datetime as dt,json,re,sqlite3
from pathlib import Path
from contextlib import closing
from historical_concerts import canonical,digest,pairs
ROOT=Path(__file__).parent
FILES=tuple(f"peer_ensemble_reference_batch{i:02}.json" for i in (3,4,5))
ARTISTS={"gregorian":"The Gregorian Voices","madrigal":"Madrigal / Solistenensemble Sofia",
 "bolschoi":"Bolschoi Don Kosaken","zarewitsch":"Zarewitsch Don Kosaken",
 "alexandrow":"Alexandrow Don Kosaken","schwarzmeer":"Schwarzmeer Don Kosaken",
 "jaroff":"Don Kosaken Chor Serge Jaroff","ural":"Ural Kosaken Chor"}
DDL="""
CREATE TABLE IF NOT EXISTS itbs_peer_batch(
 sha256 TEXT PRIMARY KEY, observed_on TEXT NOT NULL, raw_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS itbs_peer_artist(
 artist_key TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS itbs_peer_observation(
 id TEXT PRIMARY KEY, batch_sha TEXT NOT NULL REFERENCES itbs_peer_batch(sha256),
 record_key TEXT NOT NULL, artist_key TEXT NOT NULL REFERENCES itbs_peer_artist(artist_key),
 country_code TEXT NOT NULL REFERENCES etbs_country(code), locality TEXT NOT NULL, venue_label TEXT,
 event_date TEXT, date_precision TEXT NOT NULL CHECK(date_precision IN ('day','month','year','unknown_year')),
 date_basis TEXT NOT NULL CHECK(date_basis IN ('event_label','publication_only','unknown')),
 event_kind TEXT NOT NULL CHECK(event_kind IN ('concert','liturgy','archive_lead','unresolved')),
 evidence_state TEXT NOT NULL CHECK(evidence_state IN ('advertised','reported_performed','archived_event','archived_poster','video_record')),
 identity_state TEXT NOT NULL CHECK(identity_state IN ('named_ensemble','unresolved_alias')),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 admission_model TEXT NOT NULL CHECK(admission_model IN ('unknown','ticketed','voluntary_collection')),
 organizer_label TEXT, attendance_state TEXT CHECK(attendance_state IS NULL OR attendance_state='sold_out'),
 note TEXT, raw_json TEXT NOT NULL,
 CHECK((date_precision='unknown_year')=(event_date IS NULL)),
 CHECK(date_basis!='unknown' OR event_date IS NULL),
 CHECK(date_basis!='publication_only' OR event_kind='unresolved'));
CREATE TABLE IF NOT EXISTS itbs_peer_price(
 observation_id TEXT NOT NULL REFERENCES itbs_peer_observation(id),
 category TEXT NOT NULL CHECK(category IN ('presale','door','from','unlabelled_tier')),
 ordinal INTEGER NOT NULL CHECK(ordinal>=0), minor INTEGER NOT NULL CHECK(typeof(minor)='integer' AND minor>=0),
 currency TEXT NOT NULL CHECK(currency='EUR'),
 PRIMARY KEY(observation_id,category,ordinal));
CREATE TABLE IF NOT EXISTS itbs_peer_research_reference(
 id TEXT PRIMARY KEY, batch_sha TEXT NOT NULL REFERENCES itbs_peer_batch(sha256),
 kind TEXT NOT NULL CHECK(kind IN ('venue_continuity','archive_lead','artist_lead')),
 source_id TEXT NOT NULL REFERENCES etbs_source(id), raw_json TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS itbs_peer_reference_all AS
 SELECT 'legacy:'||id AS observation_id,'gregorian' AS artist_key,country_code,locality,venue_name AS venue_label,
 event_date,date_precision,'event_label' AS date_basis,'concert' AS event_kind,evidence_state,
 'named_ensemble' AS identity_state,source_id,
 CASE WHEN coalesce(presale_minor,door_minor,unspecified_price_minor,range_min_minor) IS NOT NULL THEN 'ticketed' ELSE 'unknown' END AS admission_model,
 NULL AS organizer_label,NULL AS attendance_state,
 EXISTS(SELECT 1 WHERE coalesce(presale_minor,door_minor,unspecified_price_minor,range_min_minor) IS NOT NULL) AS has_prices
 FROM itbs_historical_concert
 UNION ALL
 SELECT 'peer:'||id,artist_key,country_code,locality,venue_label,event_date,date_precision,date_basis,event_kind,
 evidence_state,identity_state,source_id,admission_model,organizer_label,attendance_state,
 EXISTS(SELECT 1 FROM itbs_peer_price p WHERE p.observation_id=o.id)
 FROM itbs_peer_observation o;
"""
def url_ok(x):
    return isinstance(x,str) and re.fullmatch(r"https://[^\s]+",x) is not None
def validate(raw):
    d=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("NONFINITE")))
    if d["schema"]!="peer_ensemble_reference_staging_v1":raise ValueError("SCHEMA")
    observed=dt.date.fromisoformat(d["observed_on"])
    seen=set()
    for r in d["historical"]:
        key=r["id"]
        if not re.fullmatch(r"peer[0-9]{2}-[0-9]{3}",key) or key in seen:raise ValueError("RECORD_KEY")
        seen.add(key)
        if r["artist"] not in ARTISTS or not re.fullmatch(r"[A-Z]{2}",r["country"]):raise ValueError("ARTIST_COUNTRY")
        if not isinstance(r["locality"],str) or not r["locality"].strip() or not url_ok(r["source_url"]):raise ValueError("SOURCE_OR_LOCALITY")
        if r["venue"] is not None and (not isinstance(r["venue"],str) or not r["venue"].strip()):raise ValueError("VENUE")
        p=r["date_precision"];v=r["date"]
        if p=="unknown_year":
            if v is not None:raise ValueError("UNKNOWN_DATE")
        else:
            pattern={"day":r"\d{4}-\d{2}-\d{2}","month":r"\d{4}-\d{2}","year":r"\d{4}"}.get(p)
            if not pattern or not isinstance(v,str) or not re.fullmatch(pattern,v):raise ValueError("DATE")
            date=dt.date.fromisoformat(v+{"day":"","month":"-01","year":"-01-01"}[p])
            if not 1900<=date.year<=observed.year+2:raise ValueError("DATE_RANGE")
            if date>observed and r["evidence"]!="advertised":raise ValueError("FUTURE_PERFORMANCE")
        if r["evidence"] not in ("advertised","reported_performed","archived_event","archived_poster","video_record"):raise ValueError("EVIDENCE")
        prices=r["prices"]
        if prices is not None:
            if type(prices) is not dict or prices.get("currency")!="EUR" or set(prices)-{"currency","presale_minor","door_minor","from_minor","tiers_minor"} or len(prices)<2:raise ValueError("PRICE_SCHEMA")
            for k,n in prices.items():
                if k=="currency":continue
                vals=n if k=="tiers_minor" else [n]
                if not isinstance(vals,list) or not vals or len(vals)>20 or any(type(x) is not int or not 0<=x<=100000000 for x in vals):raise ValueError("PRICE_VALUE")
    for group in ("current_venue_continuity","archive_leads","artist_leads"):
        for r in d.get(group,[]):
            if not url_ok(r["source_url"]):raise ValueError("REFERENCE_URL")
    return d

def classification(r):
    # Explicit reviewed exceptions for the immutable source records; do not infer
    # a concert date from a publication, or resolve an uncertain name match.
    k=r["id"]
    kind="liturgy" if k=="peer03-005" else "archive_lead" if k=="peer03-008" else "unresolved" if k=="peer03-011" else "concert"
    basis="publication_only" if k=="peer03-011" else "unknown" if r["date"] is None else "event_label"
    identity="unresolved_alias" if k=="peer03-007" else "named_ensemble"
    admission="voluntary_collection" if k in ("peer03-004","peer03-006") else "ticketed" if r["prices"] else "unknown"
    return kind,basis,identity,admission

def load(c,raws):
    parsed=[(raw,validate(raw)) for raw in raws]
    allkeys=[r["id"] for _,d in parsed for r in d["historical"]]
    if len(allkeys)!=len(set(allkeys)):raise ValueError("CROSS_BATCH_RECORD_KEY")
    c.execute("PRAGMA foreign_keys=ON")
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='itbs_historical_concert'").fetchone():raise ValueError("HISTORICAL_REGISTRY_REQUIRED")
    c.executescript(DDL)
    with c:
        c.executemany("INSERT OR IGNORE INTO itbs_peer_artist VALUES(?,?)",ARTISTS.items())
        for raw,d in parsed:
            h=digest(raw);obs=d["observed_on"]
            c.execute("INSERT OR IGNORE INTO itbs_peer_batch VALUES(?,?,?)",(h,obs,raw))
            def source(r):
                sid="peer-reference:"+digest(canonical([r["source_url"],obs]))
                c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"public_peer_reference",r["source_url"],obs,"link_reference"))
                return sid
            for r in d["historical"]:
                sid=source(r);identity=digest(canonical(r));kind,basis,alias,admission=classification(r)
                old=c.execute("SELECT id FROM itbs_peer_observation WHERE record_key=?",(r["id"],)).fetchall()
                if old and old!=[(identity,)]:raise ValueError("RECORD_KEY_CHANGED")
                c.execute("INSERT OR IGNORE INTO itbs_peer_observation VALUES("+",".join("?" for _ in range(19))+")",
                  (identity,h,r["id"],r["artist"],r["country"],r["locality"],r["venue"],r["date"],r["date_precision"],basis,kind,r["evidence"],alias,sid,admission,r.get("organizer"),r.get("attendance_state"),r.get("note"),canonical(r)))
                for k,v in (r["prices"] or {}).items():
                    if k=="currency":continue
                    cat={"presale_minor":"presale","door_minor":"door","from_minor":"from","tiers_minor":"unlabelled_tier"}[k]
                    for i,n in enumerate(v if k=="tiers_minor" else [v]):
                        c.execute("INSERT OR IGNORE INTO itbs_peer_price VALUES(?,?,?,?,?)",(identity,cat,i,n,"EUR"))
            for group,kind in (("current_venue_continuity","venue_continuity"),("archive_leads","archive_lead"),("artist_leads","artist_lead")):
                for r in d.get(group,[]):
                    c.execute("INSERT OR IGNORE INTO itbs_peer_research_reference VALUES(?,?,?,?,?)",(digest(canonical([kind,r])),h,kind,source(r),canonical(r)))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return summary(c)
def summary(c):
    return {"observations":c.execute("SELECT count(*) FROM itbs_peer_reference_all").fetchone()[0],
        "supplement":c.execute("SELECT count(*) FROM itbs_peer_observation").fetchone()[0],
        "by_artist":dict(c.execute("SELECT artist_key,count(*) FROM itbs_peer_reference_all GROUP BY artist_key")),
        "by_event_kind":dict(c.execute("SELECT event_kind,count(*) FROM itbs_peer_reference_all GROUP BY event_kind")),
        "priced_observations":c.execute("SELECT count(*) FROM itbs_peer_reference_all WHERE has_prices").fetchone()[0],
        "research_references":dict(c.execute("SELECT kind,count(*) FROM itbs_peer_research_reference GROUP BY kind")),
        "scope":"observations_not_unique_events_qualified_venues_or_bookings"}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--input-dir",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        print(json.dumps(load(c,[(a.input_dir/f).read_text(encoding="utf-8") for f in FILES]),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
