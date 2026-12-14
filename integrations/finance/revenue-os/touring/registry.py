"""Touring registry staging on Fujitsu; one bounded OSM pilot; no outbound outreach."""
import argparse, datetime as dt, hashlib, json, os, re, sqlite3, stat
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT=Path(__file__).parent
SOURCE="https://overpass-api.de/api/interpreter"
SCOPE="Munich-area pilot bbox 48.05,11.35,48.25,11.75 (not official city limits)"
BBOX=(48.05,11.35,48.25,11.75)
QUERY='[out:json][timeout:35];(nwr["amenity"="place_of_worship"]["religion"="christian"](48.05,11.35,48.25,11.75);nwr["amenity"="theatre"](48.05,11.35,48.25,11.75);nwr["amenity"="concert_hall"](48.05,11.35,48.25,11.75);nwr["theatre:type"="concert_hall"](48.05,11.35,48.25,11.75););out center;'
ATTR="© OpenStreetMap contributors — https://www.openstreetmap.org/copyright"
LIC="ODbL-1.0"
def optional(tags,key,maxlen=512):
    v=tags.get(key)
    return v.strip()[:maxlen] or None if isinstance(v,str) else None
def public_website(tags):
    v=optional(tags,"website") or optional(tags,"contact:website")
    if v:
        u=urlsplit(v)
        if u.scheme in ("https","http") and u.hostname and not u.username and not u.password:return v
    return None
def candidate(e):
    if not isinstance(e,dict) or e.get("type") not in {"node","way","relation"} or type(e.get("id")) is not int or e["id"]<=0:return None
    t=e.get("tags",{})
    if not isinstance(t,dict):return None
    a=t.get("amenity")
    if a=="place_of_worship" and t.get("religion")=="christian":cat="christian_worship"
    elif a=="concert_hall" or t.get("theatre:type")=="concert_hall":cat="concert_hall"
    elif a=="theatre":cat="theatre"
    else:return None
    coord=e if e["type"]=="node" else e.get("center",{})
    if not isinstance(coord,dict):return None
    lat,lon=coord.get("lat"),coord.get("lon")
    if type(lat) not in (int,float) or type(lon) not in (int,float) or not (BBOX[0]<=lat<=BBOX[2] and BBOX[1]<=lon<=BBOX[3]):return None
    addr=" ".join(x for x in (optional(t,"addr:street"),optional(t,"addr:housenumber")) if x) or None
    return (e["type"],e["id"],optional(t,"name"),cat,optional(t,"denomination"),lat,lon,addr,optional(t,"addr:postcode"),optional(t,"addr:city") or optional(t,"addr:place"),public_website(t),optional(t,"operator"))
def open_db(path):
    os.umask(0o077)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    s=path.parent.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_mode&0o077 or s.st_uid!=os.getuid():raise ValueError("UNSAFE_DIRECTORY")
    if path.exists():
        s=path.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_mode&0o077 or s.st_uid!=os.getuid():raise ValueError("UNSAFE_DB")
    c=sqlite3.connect(path)
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript((ROOT/"schema.sql").read_text())
    return c
def import_osm(c,raw,observed):
    doc=json.loads(raw)
    if not isinstance(doc,dict) or "remark" in doc or not isinstance(doc.get("elements"),list):raise ValueError("INCOMPLETE_OR_INVALID_SOURCE")
    items={}
    for e in doc["elements"]:
        row=candidate(e)
        if row:items[row[:2]]=row
    if not items:raise ValueError("EMPTY_IMPORT")
    sha=hashlib.sha256(raw).hexdigest()
    with c:
        c.execute("INSERT OR IGNORE INTO import_run(source_url,scope,retrieved_at,source_sha256,attribution,license) VALUES(?,?,?,?,?,?)",(SOURCE,SCOPE,observed,sha,ATTR,LIC))
        run=c.execute("SELECT id FROM import_run WHERE source_url=? AND scope=? AND source_sha256=?",(SOURCE,SCOPE,sha)).fetchone()[0]
        c.executemany("""INSERT INTO venue_candidate(osm_type,osm_id,name,category,denomination,latitude,longitude,address,postal_code,locality_label,website,operator_label,source_run)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(osm_type,osm_id) DO UPDATE SET name=excluded.name,category=excluded.category,denomination=excluded.denomination,latitude=excluded.latitude,longitude=excluded.longitude,address=excluded.address,postal_code=excluded.postal_code,locality_label=excluded.locality_label,website=excluded.website,operator_label=excluded.operator_label,source_run=excluded.source_run""",[(*row,run) for row in items.values()])
    return len(items)
def seed(c,doc):
    if doc.get("schema")!="432-touring-seed/1":raise ValueError("INVALID_SEED")
    with c:
        for x in doc["organizations"]:
            c.execute("""INSERT INTO organization(id,name,role,country,locality,official_url) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,role=excluded.role,country=excluded.country,locality=excluded.locality,official_url=excluded.official_url""",tuple(x[k] for k in ("id","name","role","country","locality","official_url")))
        for x in doc["opportunities"]:
            c.execute("""INSERT INTO opportunity(id,organization_id,venue_label,country,locality,application_url,evidence_url,observed_date,evidence_level,qualification,fee_eur,fee_direction,contact_channel) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET evidence_url=excluded.evidence_url,observed_date=excluded.observed_date,evidence_level=excluded.evidence_level,qualification=excluded.qualification,fee_eur=excluded.fee_eur,fee_direction=excluded.fee_direction,contact_channel=excluded.contact_channel,application_url=excluded.application_url""",tuple(x.get(k) for k in ("id","organization_id","venue_label","country","locality","application_url","evidence_url","observed_date","evidence_level","qualification","fee_eur","fee_direction","contact_channel")))
        for x in doc["opportunities"]:
            c.execute("""INSERT INTO artistic_profile(opportunity_id,artistic_fit,admission_model,evidence_url,observed_date)
                VALUES(?,?,?,?,?) ON CONFLICT(opportunity_id) DO UPDATE SET artistic_fit=excluded.artistic_fit,admission_model=excluded.admission_model,evidence_url=excluded.evidence_url,observed_date=excluded.observed_date""",
                (x["id"],x.get("artistic_fit","unverified"),x.get("admission_model","unknown"),x["evidence_url"],x["observed_date"]))
def stats(c):
    return {"osm_objects_not_unique_venues":c.execute("SELECT count(*) FROM venue_candidate").fetchone()[0],
        "by_category":dict(c.execute("SELECT category,count(*) FROM venue_candidate GROUP BY category")),
        "named_objects":c.execute("SELECT count(*) FROM venue_candidate WHERE name IS NOT NULL").fetchone()[0],
        "with_website":c.execute("SELECT count(*) FROM venue_candidate WHERE website IS NOT NULL").fetchone()[0],
        "organizations":c.execute("SELECT count(*) FROM organization").fetchone()[0],
        "researched_opportunities":c.execute("SELECT count(*) FROM opportunity").fetchone()[0],
        "opportunity_evidence":dict(c.execute("SELECT evidence_level,count(*) FROM opportunity GROUP BY evidence_level")),
        "artistic_fit":dict(c.execute("SELECT artistic_fit,count(*) FROM artistic_profile GROUP BY artistic_fit")),
        "admission_model":dict(c.execute("SELECT admission_model,count(*) FROM artistic_profile GROUP BY admission_model")),
        "confirmed_bookings":c.execute("SELECT count(*) FROM opportunity WHERE booking_status='confirmed'").fetchone()[0],
        "municipality_ags_unresolved":c.execute("SELECT count(*) FROM venue_candidate WHERE municipality_ags IS NULL").fetchone()[0],
        "attribution":ATTR,"scope":SCOPE}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True,type=Path);p.add_argument("--fetch-pilot",action="store_true")
    p.add_argument("--seed",action="store_true");a=p.parse_args()
    with closing(open_db(a.db)) as c:
        if a.seed:seed(c,json.loads((ROOT/"seed.json").read_text()))
        if a.fetch_pilot:
            # One request only, no retries or mirror rotation. National extraction uses regional PBF later.
            req=Request(SOURCE,data=urlencode({"data":QUERY}).encode(),headers={"User-Agent":"432-Revenue-OS-Touring-research/0.1 (bounded single pilot)"})
            with urlopen(req,timeout=60) as r:raw=r.read(8_000_001)
            if len(raw)>8_000_000:raise ValueError("SOURCE_TOO_LARGE")
            print("IMPORTED_OSM_OBJECTS",import_osm(c,raw,dt.datetime.now(dt.timezone.utc).isoformat()))
        print(json.dumps(stats(c),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
