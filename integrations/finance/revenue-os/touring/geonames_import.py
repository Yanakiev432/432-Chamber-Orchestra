"""Import GeoNames administrative discovery references, not legal boundaries."""
import argparse,datetime as dt,hashlib,sqlite3
from pathlib import Path
from contextlib import closing
BASE="https://download.geonames.org/export/dump/"
FILES=("admin1CodesASCII.txt","admin2Codes.txt")
def parse(raw,level,allowed):
    result={}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():continue
        parts=line.split("\t")
        if len(parts)!=4:raise ValueError("BAD_SOURCE_ROW")
        code,name,ascii_name,geo_id=parts
        chunks=code.split(".")
        if chunks[0] not in allowed:continue
        if len(chunks)!=level+1 or not geo_id.isdecimal() or not name.strip():raise ValueError("BAD_ADMIN_ROW")
        if code in result and result[code]!=(name,geo_id):raise ValueError("DUPLICATE_ADMIN_CODE")
        result[code]=(name,geo_id)
    return result
def load(c,a,b,observed):
    allowed={x[0] for x in c.execute("SELECT country_code FROM itbs_market_profile")}
    rows=[parse(a,1,allowed),parse(b,2,allowed)]
    if not all(rows):raise ValueError("EMPTY_SOURCE")
    # Keep snapshots separate and preserve original source codes. Parent only when source has one.
    pair=hashlib.sha256(a+b"\0"+b).hexdigest()
    prefix="geonames:"+pair+":"
    missing=0
    with c:
        for i,(raw,data) in enumerate(zip((a,b),rows),1):
            sha=hashlib.sha256(raw).hexdigest()
            source=prefix+str(i)
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,edition,license_status,sha256) VALUES(?,?,?,?,?,?,?)",(source,"geonames_discovery",BASE+FILES[i-1],observed,pair,"CC BY 4.0 — GeoNames, https://www.geonames.org/",sha))
            for code,(name,geo_id) in data.items():
                parent_code=code.rsplit(".",1)[0]
                parent=prefix+parent_code if i==2 and parent_code in rows[0] else None
                if i==2 and parent is None:missing+=1
                c.execute("INSERT OR IGNORE INTO etbs_geo_unit(id,country_code,scheme,external_id,native_level,native_name,parent_id,source_id) VALUES(?,?,?,?,?,?,?,?)",(prefix+code,code.split(".")[0],"geonames_discovery",code,"ADM"+str(i),name,parent,source))
    return {"snapshot":pair,"adm1":len(rows[0]),"adm2":len(rows[1]),"adm2_without_source_parent":missing,"countries":len({k.split(".")[0] for r in rows for k in r})}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--input-dir",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        raw=[(a.input_dir/f).read_bytes() for f in FILES]
        if len(raw[0])>2_000_000 or len(raw[1])>20_000_000:raise SystemExit("SIZE_LIMIT")
        print("GEONAMES",load(c,*raw,dt.datetime.now(dt.timezone.utc).isoformat()))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
        print("FK_VIOLATIONS",len(c.execute("PRAGMA foreign_key_check").fetchall()))
        print("SOURCE_ATTRIBUTION GeoNames CC BY 4.0 — https://www.geonames.org/")
