"""BKG VG250 land-area snapshot; preserve actual German hierarchy, not NUTS."""
import argparse,datetime as dt,hashlib,json,math,re,sqlite3
from pathlib import Path
from contextlib import closing
from berlin_alkis import DDL,CATEGORIES
BASE="https://sgx.geodatenzentrum.de/wfs_vg250"
ATTR="© BKG (2026) dl-de/by-2-0; land-only selection GF=4; modified by 432 Revenue OS; https://www.bkg.bund.de ; https://www.govdata.de/dl-de/by-2-0 ; data sources: https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf"
LEVELS=(("lan",2,16),("rbz",3,19),("krs",5,401))
def parse(raw,kind,length,expected):
    d=json.loads(raw);fs=d["features"]
    if d.get("type")!="FeatureCollection" or len(fs)!=d.get("numberReturned") or len(fs)!=d.get("numberMatched"):raise ValueError("INCOMPLETE_COLLECTION")
    if d.get("crs",{}).get("properties",{}).get("name")!="urn:ogc:def:crs:CRS::84":raise ValueError("UNEXPECTED_CRS")
    out={}
    for f in fs:
        p=f["properties"]
        if p["gf"]!=4:continue
        code=p["ags"];name=p["gen"]
        if not re.fullmatch(r"[0-9]{"+str(length)+r"}",code) or code in out or p["sn_l"]!=code[:2] or not isinstance(name,str) or not name.strip() or not isinstance(p["bez"],str):raise ValueError("BAD_FEATURE")
        g=f["geometry"];polys=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]] if g["type"]=="Polygon" else None
        if not polys:raise ValueError("BAD_GEOMETRY")
        for poly in polys:
            if not poly:raise ValueError("EMPTY_POLYGON")
            for ring in poly:
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError("BAD_RING")
                for point in ring:
                    if len(point)!=2 or not all(type(v) in (float,int) and math.isfinite(v) for v in point) or not (5<point[0]<16 and 47<point[1]<56):raise ValueError("BAD_COORDINATE")
        out[code]=(name,p["bez"],json.dumps(g,separators=(",",":"),allow_nan=False))
    if len(out)!=expected:raise ValueError("UNEXPECTED_LAND_COUNT")
    return out
def load(c,raws,observed):
    layers=[parse(raw,*level) for raw,level in zip(raws,LEVELS,strict=True)]
    lands,regions,counties=layers
    if set(lands)!={f"{i:02}" for i in range(1,17)} or any(k[:2] not in lands for k in (*regions,*counties)):raise ValueError("MISSING_LAND")
    if any(k[:3] not in regions and k[:2] in {r[:2] for r in regions} for k in counties):raise ValueError("MISSING_REGIERUNGSBEZIRK")
    snapshot=hashlib.sha256(b"\0".join(raws)).hexdigest();prefix="bkg-vg250:"+snapshot+":"
    c.executescript(DDL)
    with c:
        for i,(raw,(kind,_,_),rows) in enumerate(zip(raws,LEVELS,layers,strict=True)):
            sid=prefix+kind
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,edition,license_status,sha256) VALUES(?,?,?,?,?,?,?)",(sid,"official_bkg_vg250_wfs",BASE+"?service=WFS&version=2.0.0&request=GetFeature&typeNames=vg250%3Avg250_"+kind+"&outputFormat=application%2Fjson&srsName=urn%3Aogc%3Adef%3Acrs%3AOGC%3A%3ACRS84",observed,snapshot,ATTR,hashlib.sha256(raw).hexdigest()))
            for code,(name,level,g) in sorted(rows.items()):
                parent=None if i==0 else prefix+(code[:3] if i==2 and code[:3] in regions else code[:2])
                gid=prefix+code
                c.execute("INSERT OR IGNORE INTO etbs_geo_unit(id,country_code,scheme,external_id,native_level,native_name,parent_id,source_id) VALUES(?,?,?,?,?,?,?,?)",(gid,"DE","bkg_vg250_land",code,level,name,parent,sid))
                c.execute("INSERT OR IGNORE INTO itbs_geo_boundary VALUES(?,?,?)",(gid,g,"EPSG:4326"))
                if i==2 and code[:2]!="11":
                    for cat in CATEGORIES:c.execute("INSERT OR IGNORE INTO itbs_research_cell(geo_unit_id,category) VALUES(?,?)",(gid,cat))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return {"snapshot":snapshot,"lands":len(lands),"regierungsbezirke":len(regions),"counties":len(counties),"new_scope_cells":(len(counties)-1)*len(CATEGORIES),"by_land":{code:sum(k.startswith(code) for k in counties) for code in sorted(lands)}}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--input-dir",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    raws=[(a.input_dir/f"bkg-{kind}.json").read_bytes() for kind,_,_ in LEVELS]
    if any(len(x)>60_000_000 for x in raws):raise SystemExit("SOURCE_SIZE")
    with closing(sqlite3.connect(a.db)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        print(json.dumps(load(c,raws,dt.datetime.now(dt.timezone.utc).isoformat()),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
