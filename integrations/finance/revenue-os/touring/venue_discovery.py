"""R03: regional licensed venue discovery, not booking qualification.

The ODbL-derived extract remains a separate data file, not merged into the
proprietary domain registry. Only public map attributes, no personal contacts.
No crawler, network, scheduler, model or external actions.
"""
import argparse, datetime as dt, hashlib, json, math, os, re, sqlite3, stat, struct, unicodedata
from pathlib import Path
from contextlib import closing

LAYERS={
    "gis_osm_pofw_free":("POINT","worship"),
    "gis_osm_pofw_a_free":("MULTIPOLYGON","worship"),
    "gis_osm_pois_free":("POINT","poi"),
    "gis_osm_pois_a_free":("MULTIPOLYGON","poi"),
}
POI_CLASSES=("theatre","arts_centre","community_centre","museum","castle","town_hall","university","college","library","concert_hall")
ATTR="© OpenStreetMap contributors — https://www.openstreetmap.org/copyright; Geofabrik regional extract"
LICENSE="ODbL-1.0"
HEX=re.compile(r"^[0-9a-f]{64}$")
DDL="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS discovery_source(
 id TEXT PRIMARY KEY, source_url TEXT NOT NULL, archive_sha256 TEXT NOT NULL,
 gpkg_sha256 TEXT NOT NULL, source_as_of TEXT NOT NULL, imported_at TEXT NOT NULL,
 boundary_snapshot TEXT NOT NULL, license TEXT NOT NULL, attribution TEXT NOT NULL,
 CHECK(length(archive_sha256)=64 AND length(gpkg_sha256)=64 AND length(boundary_snapshot)=64)
);
CREATE TABLE IF NOT EXISTS discovery_feature(
 source_id TEXT NOT NULL REFERENCES discovery_source(id), layer TEXT NOT NULL,
 fid INTEGER NOT NULL, osm_id_label TEXT NOT NULL, source_fclass TEXT NOT NULL,
 name TEXT, normalized_name TEXT, category TEXT NOT NULL, longitude REAL NOT NULL,
 latitude REAL NOT NULL, coordinate_method TEXT NOT NULL CHECK(coordinate_method IN ('source_point','interior_scanline')),
 district_code TEXT, district_name TEXT,
 assignment TEXT NOT NULL CHECK(assignment IN ('within_one_district','outside_or_boundary','ambiguous')),
 evidence_state TEXT NOT NULL DEFAULT 'map_candidate' CHECK(evidence_state='map_candidate'),
 PRIMARY KEY(source_id,layer,fid),
 CHECK((district_code IS NULL)=(district_name IS NULL)),
 CHECK((assignment='within_one_district')=(district_code IS NOT NULL)),
 CHECK(longitude BETWEEN -180 AND 180 AND latitude BETWEEN -90 AND 90)
);
CREATE INDEX IF NOT EXISTS discovery_district ON discovery_feature(source_id,district_code,category);
CREATE INDEX IF NOT EXISTS discovery_name ON discovery_feature(source_id,normalized_name);
CREATE TABLE IF NOT EXISTS discovery_possible_duplicate(
 source_id TEXT NOT NULL, layer_a TEXT NOT NULL, fid_a INTEGER NOT NULL,
 layer_b TEXT NOT NULL, fid_b INTEGER NOT NULL, distance_m REAL NOT NULL,
 reason TEXT NOT NULL CHECK(reason='same_normalized_name_within_50m'),
 PRIMARY KEY(source_id,layer_a,fid_a,layer_b,fid_b),
 FOREIGN KEY(source_id,layer_a,fid_a) REFERENCES discovery_feature(source_id,layer,fid),
 FOREIGN KEY(source_id,layer_b,fid_b) REFERENCES discovery_feature(source_id,layer,fid),
 CHECK(distance_m>=0 AND distance_m<=50)
);
"""
def sha_file(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def readonly(path):
    c=sqlite3.connect(Path(path).resolve(strict=True).as_uri()+"?mode=ro",uri=True)
    c.execute("PRAGMA query_only=ON");c.execute("PRAGMA trusted_schema=OFF")
    return c
def normalized(name):
    if not name or not isinstance(name,str):return None
    s=" ".join(unicodedata.normalize("NFKC",name).casefold().split())
    return s or None

def geometry(blob,bounds=(12,51,15,54)):
    """Strict 2D standard GeoPackage geometry, CRS84 source verified separately."""
    if not isinstance(blob,bytes) or not 8<len(blob)<=4_000_000 or blob[:3]!=b"GP\x00":raise ValueError("GPKG_HEADER")
    flag=blob[3];env=(flag>>1)&7
    if flag&0xf0 or env not in (0,1):raise ValueError("GPKG_FLAGS")
    order="<" if flag&1 else ">"
    if struct.unpack_from(order+"i",blob,4)[0]!=100000:raise ValueError("GEOMETRY_SRS")
    pos=8+env*32
    def read(fmt,endian):
        nonlocal pos
        size=struct.calcsize(endian+fmt)
        if pos+size>len(blob):raise ValueError("TRUNCATED_WKB")
        ans=struct.unpack_from(endian+fmt,blob,pos);pos+=size
        return ans
    def count(endian):
        n=read("I",endian)[0]
        if n>100000:raise ValueError("WKB_COUNT")
        return n
    def point(endian):
        x,y=read("dd",endian)
        if not (math.isfinite(x) and math.isfinite(y) and bounds[0]<x<bounds[2] and bounds[1]<y<bounds[3]):raise ValueError("WKB_COORDINATES")
        return x,y
    def parse(depth=0):
        if depth>1:raise ValueError("WKB_DEPTH")
        endian=read("B","<")[0]
        if endian not in (0,1):raise ValueError("WKB_ENDIAN")
        endian="<" if endian==1 else ">"
        typ=read("I",endian)[0]
        if typ==1:return typ,point(endian)
        if typ==3:
            rings=[]
            for _ in range(count(endian)):
                ring=[point(endian) for _ in range(count(endian))]
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError("WKB_RING")
                rings.append(ring)
            if not rings:raise ValueError("WKB_EMPTY")
            return typ,rings
        if typ==6:
            polys=[]
            for _ in range(count(endian)):
                t,p=parse(depth+1)
                if t!=3:raise ValueError("WKB_MULTI")
                polys.append(p)
            if not polys:raise ValueError("WKB_EMPTY")
            return typ,polys
        raise ValueError("WKB_TYPE")
    typ,val=parse()
    if pos!=len(blob):raise ValueError("WKB_TRAILING")
    return typ,val

def ring_position(p,ring):
    """0 outside, 1 strictly inside, -1 on boundary."""
    x,y=p;inside=False
    for (a,b),(c,d) in zip(ring,ring[1:]):
        if min(a,c)-1e-10<=x<=max(a,c)+1e-10 and min(b,d)-1e-10<=y<=max(b,d)+1e-10:
            if abs((x-a)*(d-b)-(y-b)*(c-a))<=1e-10*max(math.hypot(c-a,d-b),1e-12):
                return -1
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:inside=not inside
    return int(inside)
def poly_position(p,poly):
    outer=ring_position(p,poly[0])
    if outer!=1:return outer
    for hole in poly[1:]:
        q=ring_position(p,hole)
        if q==-1:return -1
        if q==1:return 0
    return 1
def bbox(poly):
    xs,ys=zip(*poly[0]);return min(xs),min(ys),max(xs),max(ys)
def interior(polys):
    """Choose a point strictly within source polygon, not an entrance/centroid."""
    best=None
    for poly in polys:
        _,y0,_,y1=bbox(poly)
        for frac in (.5,.25,.75,.125,.875):
            y=y0+(y1-y0)*frac
            hits=[]
            for ring in poly:
                for (a,b),(c,d) in zip(ring,ring[1:]):
                    if (b>y)!=(d>y):hits.append(a+(c-a)*(y-b)/(d-b))
            hits.sort()
            for a,b in zip(hits[::2],hits[1::2]):
                if b<=a:continue
                p=((a+b)/2,y)
                if poly_position(p,poly)==1 and (best is None or b-a>best[0]):best=(b-a,p)
    if best is None:raise ValueError("NO_INTERIOR_POINT")
    return best[1]
def representative(blob,expected,bounds=(12,51,15,54)):
    typ,val=geometry(blob,bounds)
    if expected=="POINT" and typ==1:return val,"source_point"
    if expected=="MULTIPOLYGON" and typ==6:return interior(val),"interior_scanline"
    raise ValueError("LAYER_GEOMETRY_MISMATCH")

def districts(domain,snapshot):
    if not HEX.fullmatch(snapshot):raise ValueError("BAD_BOUNDARY_SNAPSHOT")
    with closing(readonly(domain)) as c:
        rows=c.execute("""SELECT g.external_id,g.native_name,b.geometry_json,b.crs
        FROM etbs_geo_unit g JOIN itbs_geo_boundary b ON b.geo_unit_id=g.id
        JOIN etbs_source s ON s.id=g.source_id WHERE g.scheme='berlin_alkis'
        AND g.native_level='Bezirk' AND s.edition=? AND g.id LIKE ?""",
        (snapshot,"berlin-alkis:"+snapshot+":%")).fetchall()
    if len(rows)!=12 or {r[0] for r in rows}!={f"110000{i:02}" for i in range(1,13)}:raise ValueError("INCOMPLETE_BOUNDARIES")
    result=[]
    for code,name,raw,crs in rows:
        g=json.loads(raw)
        if crs!="EPSG:4326":raise ValueError("BOUNDARY_CRS")
        polys=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]] if g["type"]=="Polygon" else None
        if not polys:raise ValueError("BOUNDARY_GEOMETRY")
        result.append((code,name,[(bbox(poly),poly) for poly in polys]))
    return sorted(result)
def assign(p,boundaries):
    matches=[];border=False
    for code,name,polys in boundaries:
        for (x0,y0,x1,y1),poly in polys:
            if not (x0<=p[0]<=x1 and y0<=p[1]<=y1):continue
            state=poly_position(p,poly)
            if state==-1:border=True
            if state==1:matches.append((code,name));break
    if len(matches)==1 and not border:return (*matches[0],"within_one_district")
    return None,None,"ambiguous" if matches or border else "outside_or_boundary"

def extract(gpkg,boundaries,bounds=(12,51,15,54)):
    rows=[]
    with closing(readonly(gpkg)) as c:
        srs=c.execute("SELECT srs_name,definition FROM gpkg_spatial_ref_sys WHERE srs_id=100000").fetchone()
        if not srs or srs[0]!="WGS 84 (CRS84)" or 'AXIS["Longitude",EAST]' not in srs[1] or 'AXIS["Latitude",NORTH]' not in srs[1]:raise ValueError("SOURCE_CRS")
        for layer,(geomtype,kind) in LAYERS.items():
            meta=c.execute("SELECT column_name,geometry_type_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?",(layer,)).fetchone()
            if meta!=("geom",geomtype,100000):raise ValueError("LAYER_SCHEMA")
            where="(fclass='christian' OR fclass GLOB 'christian_*')" if kind=="worship" else "fclass IN ("+",".join("?" for _ in POI_CLASSES)+")"
            params=() if kind=="worship" else POI_CLASSES
            for fid,osm_id,fclass,name,blob in c.execute("SELECT fid,osm_id,fclass,name,geom FROM "+layer+" WHERE "+where+" ORDER BY fid",params):
                if type(fid) is not int or fid<1 or not isinstance(osm_id,str) or not re.fullmatch(r"-?[0-9]+",osm_id) or (name is not None and not isinstance(name,str)):raise ValueError("SOURCE_ROW")
                p,method=representative(blob,geomtype,bounds)
                code,district,state=assign(p,boundaries)
                rows.append((layer,fid,osm_id,fclass,name,normalized(name),"christian_worship" if kind=="worship" else fclass,p[0],p[1],method,code,district,state))
    if not rows:raise ValueError("EMPTY_EXTRACT")
    return rows

def distance(a,b):
    # Local Berlin screening only; not a travel distance or identity proof.
    lon1,lat1=a;lon2,lat2=b
    p=math.radians((lat1+lat2)/2)
    return 6371008.8*math.hypot(math.radians(lat2-lat1),math.radians(lon2-lon1)*math.cos(p))
def duplicate_pairs(rows):
    groups={}
    for r in rows:
        if r[5] and r[12]=="within_one_district":groups.setdefault(r[5],[]).append(r)
    for group in groups.values():
        group=sorted(group,key=lambda r:(r[0],r[1]))
        for i,a in enumerate(group):
            for b in group[i+1:]:
                d=distance(a[7:9],b[7:9])
                if d<=50:yield (a[0],a[1],b[0],b[1],d,"same_normalized_name_within_50m")

def load(c,rows,*,url,archive_sha,gpkg_sha,as_of,snapshot,now,region='berlin'):
    if not all(HEX.fullmatch(v) for v in (archive_sha,gpkg_sha,snapshot)):raise ValueError("BAD_HASH")
    if not re.fullmatch(r"[a-z0-9-]{1,60}",region):raise ValueError("BAD_REGION")
    sid="geofabrik-"+region+":"+archive_sha+":"+snapshot
    c.executescript(DDL)
    with c:
        if c.execute("SELECT 1 FROM discovery_source WHERE id=?",(sid,)).fetchone():raise ValueError("SNAPSHOT_EXISTS")
        c.execute("INSERT INTO discovery_source VALUES(?,?,?,?,?,?,?,?,?)",(sid,url,archive_sha,gpkg_sha,as_of,now,snapshot,LICENSE,ATTR))
        c.executemany("INSERT INTO discovery_feature(source_id,layer,fid,osm_id_label,source_fclass,name,normalized_name,category,longitude,latitude,coordinate_method,district_code,district_name,assignment) VALUES("+",".join("?" for _ in range(14))+")",[(sid,*r) for r in rows])
        c.executemany("INSERT INTO discovery_possible_duplicate VALUES(?,?,?,?,?,?,?)",[(sid,*r) for r in duplicate_pairs(rows)])
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return sid

def summary(c):
    sources=c.execute("SELECT id,source_url,source_as_of,boundary_snapshot,license,attribution FROM discovery_source ORDER BY id").fetchall()
    if len(sources)!=1:raise ValueError("SINGLE_SNAPSHOT_REQUIRED")
    sid,*metadata=sources[0]
    return {"source_id":sid,"source":dict(zip(("url","as_of","boundary_snapshot","license","attribution"),metadata)),
        "raw_candidates":c.execute("SELECT count(*) FROM discovery_feature WHERE source_id=?",(sid,)).fetchone()[0],
        "assignment":dict(c.execute("SELECT assignment,count(*) FROM discovery_feature WHERE source_id=? GROUP BY assignment",(sid,))),
        "within_by_category":dict(c.execute("SELECT category,count(*) FROM discovery_feature WHERE source_id=? AND assignment='within_one_district' GROUP BY category",(sid,))),
        "within_by_district":[list(x) for x in c.execute("SELECT district_code,district_name,count(*) FROM discovery_feature WHERE source_id=? AND assignment='within_one_district' GROUP BY district_code,district_name ORDER BY district_code",(sid,))],
        "within_named":c.execute("SELECT count(*) FROM discovery_feature WHERE source_id=? AND assignment='within_one_district' AND normalized_name IS NOT NULL",(sid,)).fetchone()[0],
        "possible_duplicate_pairs":c.execute("SELECT count(*) FROM discovery_possible_duplicate WHERE source_id=?",(sid,)).fetchone()[0],
        "repeat_layer_osm_id_groups":c.execute("SELECT count(*) FROM (SELECT layer,osm_id_label FROM discovery_feature WHERE source_id=? GROUP BY layer,osm_id_label HAVING count(*)>1)",(sid,)).fetchone()[0],
        "scope":"map_features_not_unique_venues_or_bookings"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True,type=Path)
    p.add_argument("--gpkg",type=Path);p.add_argument("--archive",type=Path)
    p.add_argument("--domain",type=Path);p.add_argument("--snapshot")
    p.add_argument("--archive-sha");p.add_argument("--source-as-of")
    p.add_argument("--summary",action="store_true");a=p.parse_args()
    if a.summary:
        with closing(readonly(a.db)) as c:print(json.dumps(summary(c),ensure_ascii=False));return
    if not all((a.gpkg,a.archive,a.domain,a.snapshot,a.archive_sha,a.source_as_of)):raise SystemExit("INPUTS_REQUIRED")
    if a.db.exists():raise SystemExit("OUTPUT_EXISTS")
    if sha_file(a.archive)!=a.archive_sha:raise SystemExit("ARCHIVE_HASH_MISMATCH")
    # Require the supplied GeoPackage to be exactly the archived member.
    import zipfile
    with zipfile.ZipFile(a.archive) as z:
        info=z.getinfo("berlin.gpkg")
        if info.file_size!=a.gpkg.stat().st_size or info.file_size>500_000_000:raise SystemExit("MEMBER_SIZE")
        with z.open(info) as f:inside_sha=hashlib.file_digest(f,"sha256").hexdigest()
    gpkg_sha=sha_file(a.gpkg)
    if gpkg_sha!=inside_sha:raise SystemExit("MEMBER_HASH_MISMATCH")
    rows=extract(a.gpkg,districts(a.domain,a.snapshot))
    os.umask(0o077)
    with closing(sqlite3.connect(a.db)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        load(c,rows,url="https://download.geofabrik.de/europe/germany/berlin/berlin-261208-free.gpkg.zip",
             archive_sha=a.archive_sha,gpkg_sha=gpkg_sha,as_of=a.source_as_of,snapshot=a.snapshot,
             now=dt.datetime.now(dt.timezone.utc).isoformat())
        print(json.dumps(summary(c),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
        print("FK_VIOLATIONS",len(c.execute("PRAGMA foreign_key_check").fetchall()))
if __name__=="__main__":main()
