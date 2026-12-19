"""Import a screened regional research batch without updating existing opportunities."""
import argparse
import datetime as dt
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
FILE="dach_opportunities_20261219.json"
FIELDS={"key","name","country","locality","venue","url","source","application","level","fit","admission","channel","access","route","qualification","next_action"}
DDL="""CREATE TABLE IF NOT EXISTS itbs_regional_seed_batch(
 id TEXT PRIMARY KEY, payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64), payload_json TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS itbs_regional_batch_no_update BEFORE UPDATE ON itbs_regional_seed_batch BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BATCH'); END;
CREATE TRIGGER IF NOT EXISTS itbs_regional_batch_no_delete BEFORE DELETE ON itbs_regional_seed_batch BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BATCH'); END;
"""
def url(x):
    p=urlsplit(x)
    if p.scheme!="https" or not p.hostname or p.username or p.password:raise ValueError("URL")
def ident(x):
    if not isinstance(x,str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}",x):raise ValueError("ID")
def validate(doc):
    if set(doc)!={"schema","batch_id","observed_date","records","screened_out"} or doc["schema"]!="432-touring-regional-seed/1":raise ValueError("SCHEMA")
    ident(doc["batch_id"])
    if dt.date.fromisoformat(doc["observed_date"]).isoformat()!=doc["observed_date"]:raise ValueError("DATE")
    if type(doc["records"]) is not list or not 1<=len(doc["records"])<=100:raise ValueError("COUNT")
    if type(doc["screened_out"]) is not list or len(doc["screened_out"])>100:raise ValueError("COUNT")
    ids=set();names=set()
    for r in doc["records"]:
        if set(r)!=FIELDS:raise ValueError("FIELDS")
        ident(r["key"])
        if r["country"] not in ("AT","CH"):raise ValueError("COUNTRY")
        name=(r["country"],r["name"].casefold())
        if r["key"] in ids or name in names:raise ValueError("DUPLICATE")
        ids.add(r["key"]);names.add(name)
        for k in ("name","locality","qualification","next_action","channel"):
            if not isinstance(r[k],str) or not 1<=len(r[k].strip())<=3000:raise ValueError("TEXT")
        url(r["url"]);url(r["source"])
        if r["application"] is not None:url(r["application"])
        if r["level"] not in ("official_application","official_concert_activity") or r["fit"]!="classical_instrumental" or r["admission"] not in ("unknown","ticket_receipts"):raise ValueError("EVIDENCE")
        if (r["level"]=="official_application")!=(r["application"] is not None):raise ValueError("APPLICATION")
        if r["access"] not in ("direct_text","indexed_text") or r["route"] not in ("open_application","small_ensemble_review","local_collaboration"):raise ValueError("ACCESS_ROUTE")
    for x in doc["screened_out"]:
        if set(x)!={"name","country","url","reason"} or x["country"] not in ("AT","CH") or not x["reason"].strip():raise ValueError("SCREENED")
        url(x["url"])
    return doc
def load(c,doc):
    validate(doc)
    if c.in_transaction:raise ValueError("ACTIVE_TRANSACTION")
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(DDL)
    payload=json.dumps(doc,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    sha=hashlib.sha256(payload.encode()).hexdigest();bid=doc["batch_id"]
    result={"research_records":len(doc["records"]),"screened_out":len(doc["screened_out"]),"confirmed":0}
    with c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT payload_sha256,payload_json FROM itbs_regional_seed_batch WHERE id=?",(bid,)).fetchone()
        if old is not None:
            if tuple(old)!=(sha,payload):raise ValueError("BATCH_CONFLICT")
            return {**result,"inserted":0,"replay":True}
        for r in doc["records"]:
            key=r["key"];oid=key+"-research"
            if c.execute("SELECT 1 FROM organization WHERE id=? OR (country=? AND lower(name)=lower(?))",(key,r["country"],r["name"])).fetchone():raise ValueError("ORG_CONFLICT")
            c.execute("INSERT INTO organization(id,name,role,country,locality,official_url) VALUES(?,?,?,?,?,?)",(key,r["name"],"local_promoter",r["country"],r["locality"],r["url"]))
            c.execute("""INSERT INTO opportunity(id,organization_id,venue_label,country,locality,application_url,evidence_url,observed_date,evidence_level,qualification,fee_eur,fee_direction,contact_channel) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (oid,key,r["venue"],r["country"],r["locality"],r["application"],r["source"],doc["observed_date"],r["level"],r["qualification"],None,"unknown",r["channel"]))
            c.execute("INSERT INTO artistic_profile VALUES(?,?,?,?,?)",(oid,r["fit"],r["admission"],r["source"],doc["observed_date"]))
        c.execute("INSERT INTO itbs_regional_seed_batch VALUES(?,?,?)",(bid,sha,payload))
    return {**result,"inserted":len(doc["records"]),"replay":False}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with sqlite3.connect(a.db) as c:
        print(json.dumps(load(c,json.loads((ROOT/FILE).read_text(encoding="utf-8"))),ensure_ascii=False))
