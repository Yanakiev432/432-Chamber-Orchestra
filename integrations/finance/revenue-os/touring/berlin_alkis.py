"""Import official Berlin ALKIS districts/neighborhoods; initialize bounded research coverage.
Public licensed geography only; never infer venue suitability or contact consent."""
import argparse,datetime as dt,hashlib,json,math,re,sqlite3
from pathlib import Path
from contextlib import closing
BASE="https://gdi.berlin.de/services/wfs/"
LICENSE="Datenlizenz Deutschland – Zero – Version 2.0; Land Berlin, ALKIS; https://www.govdata.de/dl-de/zero-2-0"
CATEGORIES=("churches","concert_halls","local_promoters","festivals","recurring_series","agency_referrals")
DDL="""
CREATE TABLE IF NOT EXISTS itbs_geo_boundary (
 geo_unit_id TEXT PRIMARY KEY REFERENCES etbs_geo_unit(id),
 geometry_json TEXT NOT NULL, crs TEXT NOT NULL CHECK(crs='EPSG:4326')
);
CREATE TABLE IF NOT EXISTS itbs_research_cell (
 geo_unit_id TEXT NOT NULL REFERENCES etbs_geo_unit(id),
 category TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','in_review','reviewed')),
 evidence_source_id TEXT REFERENCES etbs_source(id),
 reviewed_at TEXT, notes TEXT,
 PRIMARY KEY(geo_unit_id,category),
 CHECK(state!='reviewed' OR (evidence_source_id IS NOT NULL AND reviewed_at IS NOT NULL))
);
"""
def parse(raw,kind,expected):
    d=json.loads(raw)
    if d.get("type")!="FeatureCollection" or d.get("numberReturned")!=expected or d.get("numberMatched")!=expected or len(d["features"])!=expected:
        raise ValueError("INCOMPLETE_COLLECTION")
    if d.get("crs",{}).get("properties",{}).get("name")!="urn:ogc:def:crs:EPSG::4326":raise ValueError("UNEXPECTED_CRS")
    out={}
    for f in d["features"]:
        p=f["properties"];code=p["name"] if kind=="district" else p["sch"]
        name=p["namgem"] if kind=="district" else p["nam"]
        if not re.fullmatch(r"110000[0-9]{2}" if kind=="district" else r"110000[0-9]{6}",code) or code in out or not isinstance(name,str) or not name.strip():raise ValueError("BAD_FEATURE")
        g=f["geometry"]
        polys=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]] if g["type"]=="Polygon" else None
        if not polys:raise ValueError("BAD_GEOMETRY")
        for poly in polys:
            if not poly:raise ValueError("EMPTY_POLYGON")
            for ring in poly:
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError("BAD_RING")
                for point in ring:
                    if len(point)!=2 or not all(type(v) in (float,int) and math.isfinite(v) for v in point) or not (13.0<point[0]<14.0 and 52.0<point[1]<53.0):raise ValueError("BAD_COORDINATE")
        out[code]=(name,json.dumps(g,separators=(",",":"),allow_nan=False))
    return out
def load(c,district_raw,neighborhood_raw,observed):
    d=parse(district_raw,"district",12); n=parse(neighborhood_raw,"neighborhood",97)
    if set(d)!={f"110000{i:02}" for i in range(1,13)} or any(k[:8] not in d for k in n):raise ValueError("DISTRICT_PARENT")
    c.executescript(DDL)
    # Stable official codes within a versioned scheme; use source hashes and retain snapshot references.
    pair=hashlib.sha256(district_raw+b"\0"+neighborhood_raw).hexdigest()
    prefix="berlin-alkis:"+pair+":"
    scheme="berlin_alkis"
    with c:
        for i,(raw,layer,rows,level) in enumerate(((district_raw,"alkis_bezirke",d,"Bezirk"),(neighborhood_raw,"alkis_ortsteile",n,"Ortsteil"))):
            sid=prefix+layer
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,edition,license_status,sha256) VALUES(?,?,?,?,?,?,?)",(sid,"official_alkis_wfs",BASE+layer,observed,pair,LICENSE,hashlib.sha256(raw).hexdigest()))
            for code,(name,geometry) in rows.items():
                gid=prefix+code
                parent=prefix+code[:8] if i else None
                c.execute("INSERT OR IGNORE INTO etbs_geo_unit(id,country_code,scheme,external_id,native_level,native_name,parent_id,source_id) VALUES(?,?,?,?,?,?,?,?)",(gid,"DE",scheme,code,level,name,parent,sid))
                c.execute("INSERT OR IGNORE INTO itbs_geo_boundary VALUES(?,?,?)",(gid,geometry,"EPSG:4326"))
                if not i:
                    for category in CATEGORIES:c.execute("INSERT OR IGNORE INTO itbs_research_cell(geo_unit_id,category) VALUES(?,?)",(gid,category))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return {"snapshot":pair,"districts":len(d),"neighborhoods":len(n),"research_cells":len(d)*len(CATEGORIES),"reviewed_cells":c.execute("SELECT count(*) FROM itbs_research_cell WHERE geo_unit_id LIKE ? AND state='reviewed'",(prefix+"%",)).fetchone()[0]}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--input-dir",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        raw=[(a.input_dir/f).read_bytes() for f in ("bezirke.json","ortsteile.json")]
        if any(len(x)>20_000_000 for x in raw):raise SystemExit("SOURCE_SIZE")
        print("BERLIN_ALKIS",load(c,*raw,dt.datetime.now(dt.timezone.utc).isoformat()))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
