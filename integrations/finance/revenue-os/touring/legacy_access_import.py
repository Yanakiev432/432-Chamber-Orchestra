"""Validated archive staging; no network, no outreach, no guessed financial values."""
import argparse,hashlib,json,re,sqlite3
from pathlib import Path
from contextlib import closing
HEX=re.compile(r"^[0-9a-f]{64}$")
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("DUPLICATE_JSON_KEY")
        d[k]=v
    return d
def validate(raw,expected):
    if not HEX.fullmatch(expected) or sha(raw)!=expected:raise ValueError("ARCHIVE_HASH_MISMATCH")
    d=json.loads(raw,object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("NONFINITE")))
    if d["format"]!="432-access-logical-export/1" or not HEX.fullmatch(d["source_sha256"]):raise ValueError("ARCHIVE_FORMAT")
    tables={}
    for t in d["tables"]:
        n=t["name"];fields=[f["name"] for f in t["fields"]]
        if n in tables or len(fields)!=len(set(fields)) or len(t["rows"])!=t["row_count"]:raise ValueError("TABLE_INVALID")
        for r in t["rows"]:
            if set(r)!=set(fields):raise ValueError("ROW_SCHEMA")
            for v in r.values():
                if isinstance(v,dict):
                    kind=v.get("kind")
                    if kind=="binary_reference":
                        if not HEX.fullmatch(v["sha256"]) or type(v["length"]) is not int or v["length"]<0:raise ValueError("BLOB_REFERENCE")
                    elif kind in ("access_datetime_unzoned","number_text","provider_numeric_text_fallback"):
                        if not isinstance(v["value"],str):raise ValueError("TYPED_VALUE")
                        if kind=="provider_numeric_text_fallback" and v.get("requires_review") is not True:raise ValueError("NUMERIC_REVIEW_REQUIRED")
                    else:raise ValueError("UNKNOWN_TYPED_VALUE")
                elif v is not None and type(v) not in (str,int,bool):raise ValueError("UNEXPECTED_SCALAR")
        tables[n]=t
    for rel in d["relationships"]:
        for side in ("primary","foreign"):
            t=tables[rel[side+"_table"]]
            if rel[side+"_column"] not in {f["name"] for f in t["fields"]}:raise ValueError("RELATION_SCHEMA")
    return d,tables
SCHEMA="""
CREATE TABLE IF NOT EXISTS itbs_access_archive (
 source_id TEXT PRIMARY KEY REFERENCES etbs_source(id),
 original_sha256 TEXT NOT NULL, manifest_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS itbs_access_table (
 source_id TEXT NOT NULL REFERENCES itbs_access_archive(source_id), table_name TEXT NOT NULL,
 schema_json TEXT NOT NULL, row_count INTEGER NOT NULL,
 PRIMARY KEY(source_id,table_name)
);
CREATE TABLE IF NOT EXISTS itbs_access_row (
 source_id TEXT NOT NULL,table_name TEXT NOT NULL,ordinal INTEGER NOT NULL,
 payload_json TEXT NOT NULL,payload_sha256 TEXT NOT NULL,
 PRIMARY KEY(source_id,table_name,ordinal),
 FOREIGN KEY(source_id,table_name) REFERENCES itbs_access_table(source_id,table_name)
);
CREATE TABLE IF NOT EXISTS itbs_legacy_agency (
 source_id TEXT NOT NULL REFERENCES itbs_access_archive(source_id), original_id TEXT NOT NULL,
 name TEXT, country_label TEXT, city_label TEXT, contacted INTEGER, responded INTEGER,
 evidence_state TEXT NOT NULL DEFAULT 'legacy_unverified' CHECK(evidence_state='legacy_unverified'),
 PRIMARY KEY(source_id,original_id)
);
"""
CITY="Tbl 00 Städte und Gemeinden im Deutschland"
VENUE="Tbl Kirchen und Saalen im Deutchland"
AGENCY="Tbl Agency Database"
def legacy_id(v):
    if type(v) is not int or v<1:raise ValueError("LEGACY_ID_INVALID")
    return str(v)
def project(c,d,tables,digest):
    source="access-logical:"+digest
    manifest={k:v for k,v in d.items() if k!="tables"}
    c.executescript(SCHEMA)
    with c:
        if c.execute("SELECT 1 FROM itbs_access_archive WHERE source_id=?",(source,)).fetchone():
            return {"status":"already_imported","source_id":source}
        c.execute("INSERT INTO etbs_source(id,source_kind,locator,observed_at,edition,license_status,sha256) VALUES(?,?,?,?,?,?,?)",
                  (source,"legacy_access_logical",d["source_file"],d["extracted_utc"],d["source_sha256"],"private_owner_archive",digest))
        c.execute("INSERT INTO itbs_access_archive VALUES(?,?,?)",(source,d["source_sha256"],canonical(manifest)))
        for n,t in tables.items():
            c.execute("INSERT INTO itbs_access_table VALUES(?,?,?,?)",(source,n,canonical(t["fields"]),t["row_count"]))
            for i,r in enumerate(t["rows"],1):
                payload=canonical(r)
                c.execute("INSERT INTO itbs_access_row VALUES(?,?,?,?,?)",(source,n,i,payload,sha(payload.encode())))
        cities={legacy_id(r["StadtID"]):r["Ortsname"] for r in tables[CITY]["rows"]}
        if len(cities)!=tables[CITY]["row_count"]:raise ValueError("DUPLICATE_CITY_ID")
        for r in tables[VENUE]["rows"]:
            original=legacy_id(r["KuSID"]);id=source+":venue:"+original
            if not isinstance(r["Kirchesname"],str) or not r["Kirchesname"].strip():raise ValueError("VENUE_NAME")
            if r["Bundesland"]!="Bayern":raise ValueError("UNREVIEWED_COUNTRY_MAPPING")
            locality=cities[legacy_id(r["OrtID"])]
            c.execute("INSERT INTO etbs_venue(id,country_code,native_name,category,address,locality_label,denomination,source_id,evidence_state) VALUES(?,?,?,?,?,?,?,?,?)",
                      (id,"DE",r["Kirchesname"],"legacy_church_or_hall",r["Addresse"],locality,r["Konfession"],source,"legacy_unverified"))
            c.execute("INSERT INTO etbs_legacy_ref VALUES(?,?,?,?,?)",(source,VENUE,original,"venue",id))
        for r in tables[AGENCY]["rows"]:
            original=legacy_id(r["ID"])
            c.execute("INSERT INTO itbs_legacy_agency(source_id,original_id,name,country_label,city_label,contacted,responded) VALUES(?,?,?,?,?,?,?)",
                      (source,original,r["Agency Name"],r["Country"],r["City"],r["contacted"],r["Responded"]))
            c.execute("INSERT INTO etbs_legacy_ref VALUES(?,?,?,?,?)",(source,AGENCY,original,"legacy_agency",source+":agency:"+original))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FOREIGN_KEY_VIOLATIONS")
    return {"status":"imported","source_id":source,"tables":len(tables),"rows":sum(t["row_count"] for t in tables.values()),"legacy_venues":tables[VENUE]["row_count"],"legacy_agencies":tables[AGENCY]["row_count"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--db",type=Path,required=True);p.add_argument("--archive",type=Path,required=True);p.add_argument("--sha256",required=True);a=p.parse_args()
    if not a.db.is_file() or a.archive.stat().st_size>10_000_000:raise SystemExit("INPUT_INVALID")
    raw=a.archive.read_bytes();d,t=validate(raw,a.sha256)
    with closing(sqlite3.connect(a.db)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        print(canonical(project(c,d,t,a.sha256)))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
if __name__=="__main__":main()
