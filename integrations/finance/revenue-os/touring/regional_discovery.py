"""Regional German map discovery using the same tested Berlin core and official BKG boundaries."""
import argparse,datetime as dt,json,re,sqlite3,os,zipfile
from pathlib import Path
from contextlib import closing
from venue_discovery import HEX,readonly,sha_file,bbox,extract,load,summary
import hashlib
# Geofabrik extracts do not all correspond to one Land (e.g. Bremen may include surroundings).
# These are explicit mappings; filtering by the official boundary is mandatory.
REGIONS={"01":"schleswig-holstein","02":"hamburg","03":"niedersachsen","04":"bremen","05":"nordrhein-westfalen","06":"hessen","07":"rheinland-pfalz","08":"baden-wuerttemberg","09":"bayern","10":"saarland","12":"brandenburg","13":"mecklenburg-vorpommern","14":"sachsen","15":"sachsen-anhalt","16":"thueringen"}
def boundaries(domain,snapshot,land):
    if not HEX.fullmatch(snapshot) or land not in REGIONS:raise ValueError("SCOPE")
    prefix="bkg-vg250:"+snapshot+":"
    with closing(readonly(domain)) as c:
        rows=c.execute("""SELECT g.external_id,g.native_name,b.geometry_json,b.crs
         FROM etbs_geo_unit g JOIN itbs_geo_boundary b ON b.geo_unit_id=g.id
         JOIN etbs_source s ON s.id=g.source_id WHERE g.scheme='bkg_vg250_land'
         AND s.edition=? AND g.id LIKE ? AND length(g.external_id)=5 AND substr(g.external_id,1,2)=?
         ORDER BY g.external_id""",(snapshot,prefix+"%",land)).fetchall()
    if not rows:raise ValueError("BOUNDARY_MISSING")
    out=[]
    for code,name,raw,crs in rows:
        if crs!="EPSG:4326":raise ValueError("CRS")
        g=json.loads(raw);polys=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]] if g["type"]=="Polygon" else None
        if not polys:raise ValueError("GEOMETRY")
        out.append((code,name,[(bbox(poly),poly) for poly in polys]))
    return out
def import_region(*,db,gpkg,archive,domain,snapshot,land,archive_sha):
    region=REGIONS[land]
    if Path(db).exists():raise ValueError("OUTPUT_EXISTS")
    if not HEX.fullmatch(archive_sha) or sha_file(archive)!=archive_sha:raise ValueError("ARCHIVE_HASH")
    match=re.fullmatch(re.escape(region)+r"-(\d{6})(?:-free)?(?:\.gpkg)?\.zip",Path(archive).name)
    if not match:raise ValueError("DATED_ARCHIVE_REQUIRED")
    dated=match.group(1)
    with zipfile.ZipFile(archive) as z:
        info=z.getinfo(region+".gpkg")
        if not 0<info.file_size<=8_000_000_000 or info.file_size!=Path(gpkg).stat().st_size:raise ValueError("MEMBER_SIZE")
        if z.getinfo("README").file_size>100_000:raise ValueError("README_SIZE")
        readme=z.read("README").decode("utf-8")
        m=re.search(r"as of (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)",readme)
        if not m or "Open Database 1.0 License" not in readme:raise ValueError("SOURCE_METADATA")
        as_of=m.group(1)
        if dt.datetime.strptime(as_of,"%Y-%m-%dT%H:%M:%SZ").strftime("%y%m%d")!=dated:raise ValueError("SOURCE_DATE_MISMATCH")
        with z.open(info) as f:inside_sha=hashlib.file_digest(f,"sha256").hexdigest()
    gpkg_sha=sha_file(gpkg)
    if gpkg_sha!=inside_sha:raise ValueError("MEMBER_HASH")
    rows=extract(gpkg,boundaries(domain,snapshot,land),bounds=(5,47,16,56))
    url=f"https://download.geofabrik.de/europe/germany/{region}/{region}-{dated}-free.gpkg.zip"
    os.umask(0o077)
    # Write a separate staging file; no partially built DB at the target path.
    temp=Path(str(db)+".building")
    if temp.exists():raise ValueError("TEMP_EXISTS")
    with closing(sqlite3.connect(temp)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        load(c,rows,url=url,archive_sha=archive_sha,gpkg_sha=gpkg_sha,as_of=as_of,snapshot=snapshot,
             now=dt.datetime.now(dt.timezone.utc).isoformat(),region=region)
        result=summary(c)
        if c.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("INTEGRITY")
    # Same-filesystem exclusive link avoids overwriting an existing approved snapshot.
    os.link(temp,db);temp.unlink()
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("db","gpkg","archive","domain"):p.add_argument("--"+arg,required=True,type=Path)
    p.add_argument("--snapshot",required=True);p.add_argument("--land",choices=REGIONS,required=True);p.add_argument("--archive-sha",required=True)
    a=p.parse_args()
    print(json.dumps(import_region(db=a.db,gpkg=a.gpkg,archive=a.archive,domain=a.domain,snapshot=a.snapshot,land=a.land,archive_sha=a.archive_sha),ensure_ascii=False))
