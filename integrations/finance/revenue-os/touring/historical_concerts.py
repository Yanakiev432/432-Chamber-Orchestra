"""Historical concert evidence, separate from current booking/venue qualification."""
import argparse,datetime as dt,hashlib,json,re,sqlite3
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).parent
FILES=("gregorian_voices_reference_2010_2020.json","gregorian_voices_reference_batch02.json")
PRICES=("presale_minor","door_minor","unspecified_price_minor","price_range_min_minor","price_range_max_minor")
STATES=set("SH HH NI HB NW HE RP BW BY SL BE BB MV SN ST TH".split())
DDL="""
CREATE TABLE IF NOT EXISTS itbs_historical_batch(
 sha256 TEXT PRIMARY KEY, artist TEXT NOT NULL, country_code TEXT NOT NULL REFERENCES etbs_country(code),
 observed_at TEXT NOT NULL, raw_json TEXT NOT NULL, CHECK(length(sha256)=64)
);
CREATE TABLE IF NOT EXISTS itbs_historical_concert(
 id TEXT PRIMARY KEY, batch_sha256 TEXT NOT NULL REFERENCES itbs_historical_batch(sha256),
 artist TEXT NOT NULL, country_code TEXT NOT NULL REFERENCES etbs_country(code),
 venue_key TEXT NOT NULL, locality TEXT NOT NULL, venue_name TEXT NOT NULL, state_code TEXT NOT NULL,
 event_date TEXT NOT NULL,date_precision TEXT NOT NULL CHECK(date_precision IN ('day','month','year')),
 evidence_state TEXT NOT NULL CHECK(evidence_state IN ('advertised','archived_event','reported_performed')),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 presale_minor INTEGER CHECK(presale_minor>=0),door_minor INTEGER CHECK(door_minor>=0),
 unspecified_price_minor INTEGER CHECK(unspecified_price_minor>=0),
 range_min_minor INTEGER CHECK(range_min_minor>=0),range_max_minor INTEGER CHECK(range_max_minor>=0),
 currency TEXT NOT NULL CHECK(currency='EUR'),attendance_reported INTEGER CHECK(attendance_reported>=0),
 note TEXT, raw_json TEXT NOT NULL,
 CHECK((range_min_minor IS NULL)=(range_max_minor IS NULL)),CHECK(range_min_minor<=range_max_minor)
);
CREATE INDEX IF NOT EXISTS itbs_historical_venue_idx ON itbs_historical_concert(country_code,artist,venue_key,event_date);
CREATE TABLE IF NOT EXISTS itbs_historical_venue_caution(
 artist TEXT NOT NULL,country_code TEXT NOT NULL REFERENCES etbs_country(code),venue_key TEXT NOT NULL,
 source_id TEXT NOT NULL REFERENCES etbs_source(id),note TEXT NOT NULL,
 PRIMARY KEY(artist,country_code,venue_key,source_id)
);
CREATE VIEW IF NOT EXISTS itbs_historical_venue_summary AS
 SELECT artist,country_code,venue_key,count(*) AS observations,count(DISTINCT event_date) AS date_labels,
 sum(evidence_state='reported_performed') AS performance_reports,
 min(event_date) AS earliest,max(event_date) AS latest
 FROM itbs_historical_concert GROUP BY artist,country_code,venue_key;
"""
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x):return hashlib.sha256(x.encode("utf-8")).hexdigest()
def pairs(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError("DUPLICATE_KEY")
        d[k]=v
    return d
def validate(raw):
    d=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("NONFINITE")))
    if d["format"]!="432-historical-concert-evidence/1" or d["artist"]!="The Gregorian Voices" or d["country"]!="DE" or d["currency"]!="EUR" or d["price_unit"]!="minor" or d["requested_period"]!=["2010","2020"]:raise ValueError("BATCH_SCOPE")
    dt.date.fromisoformat(d["observed_at"])
    if not isinstance(d["records"],list) or not 1<=len(d["records"])<=10000:raise ValueError("BATCH_COUNT")
    seen=set()
    for r in d["records"]:
        key=r["venue_key"];day=r["date"];precision=r["date_precision"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}",key) or r["state"] not in STATES:raise ValueError("VENUE_KEY")
        if precision not in ("year","month","day") or not re.fullmatch({"year":r"\d{4}","month":r"\d{4}-\d{2}","day":r"\d{4}-\d{2}-\d{2}"}[precision],day):raise ValueError("DATE_PRECISION")
        parsed=dt.date.fromisoformat(day+{"year":"-01-01","month":"-01","day":""}[precision])
        if not 2010<=parsed.year<=2020:raise ValueError("DATE_RANGE")
        if r["event_evidence"] not in ("advertised","archived_event","reported_performed"):raise ValueError("EVIDENCE")
        if not isinstance(r["source_url"],str) or not re.fullmatch(r"https://[^\s]+",r["source_url"]):raise ValueError("SOURCE")
        if any(not isinstance(r[k],str) or not r[k].strip() for k in ("locality","venue_name")):raise ValueError("VENUE")
        for k in (*PRICES,"attendance_reported"):
            n=r.get(k)
            if n is not None and (type(n) is not int or n<0 or n>100000000):raise ValueError("NUMERIC")
        lo,hi=r.get(PRICES[3]),r.get(PRICES[4])
        if (lo is None)!=(hi is None) or (lo is not None and lo>hi):raise ValueError("PRICE_RANGE")
        ident=(key,day,r["source_url"])
        if ident in seen:raise ValueError("DUPLICATE_OBSERVATION")
        seen.add(ident)
    return d
def load(c,raws):
    validated=[(raw,validate(raw)) for raw in raws]
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(DDL)
    with c:
        for raw,d in validated:
            h=digest(raw);artist=d["artist"];country=d["country"];observed=d["observed_at"]
            c.execute("INSERT OR IGNORE INTO itbs_historical_batch VALUES(?,?,?,?,?)",(h,artist,country,observed,raw))
            for r in d["records"]:
                sid="historic-concert:"+digest(canonical([r["source_url"],observed]))
                c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"historical_concert_reference",r["source_url"],observed,"link_reference"))
                identity=digest(canonical([artist,country,r]))
                c.execute("INSERT OR IGNORE INTO itbs_historical_concert VALUES("+",".join("?" for _ in range(21))+")",
                    (identity,h,artist,country,r["venue_key"],r["locality"],r["venue_name"],r["state"],r["date"],r["date_precision"],r["event_evidence"],sid,
                    *(r.get(k) for k in PRICES),"EUR",r.get("attendance_reported"),r.get("note"),canonical(r)))
        if c.execute("SELECT 1 FROM itbs_historical_concert WHERE venue_key='kappe'").fetchone():
            url="https://www.kapper-kirche.de/sonderkonzerte/"
            sid="historic-caution:"+digest(url)
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"historical_venue_policy",url,"2026-12-15","link_reference"))
            c.execute("INSERT OR IGNORE INTO itbs_historical_venue_caution VALUES(?,?,?,?,?)",("The Gregorian Voices","DE","kappe",sid,"Website says concert series and other events ceased from 2015 under church conditions; verify current policy, do not assume permanent closure."))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return summary(c)
def summary(c):
    return {"observations":c.execute("SELECT count(*) FROM itbs_historical_concert").fetchone()[0],
        "provisional_venue_keys":c.execute("SELECT count(*) FROM itbs_historical_venue_summary").fetchone()[0],
        "priced_observations":c.execute("SELECT count(*) FROM itbs_historical_concert WHERE coalesce(presale_minor,door_minor,unspecified_price_minor,range_min_minor) IS NOT NULL").fetchone()[0],
        "evidence":dict(c.execute("SELECT evidence_state,count(*) FROM itbs_historical_concert GROUP BY evidence_state")),
        "years":dict(c.execute("SELECT substr(event_date,1,4),count(*) FROM itbs_historical_concert GROUP BY substr(event_date,1,4)")),
        "cautions":c.execute("SELECT count(*) FROM itbs_historical_venue_caution").fetchone()[0],
        "scope":"historical_observations_not_current_booking_qualification"}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--input-dir",type=Path,required=True);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        print(json.dumps(load(c,[(a.input_dir/f).read_text(encoding="utf-8") for f in FILES]),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
