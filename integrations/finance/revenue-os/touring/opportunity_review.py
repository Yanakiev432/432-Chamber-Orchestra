"""Append-only evidence revisions for existing opportunities. No booking promotion."""
import argparse
import datetime as dt
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
FILE="opportunity_review_20261219.json"
ROUTES={"open_application","professional_collaboration","small_ensemble_review","local_collaboration","artistic_mismatch_review","source_recheck"}
ACCESS={"direct_text","indexed_text","index_only","unavailable"}
DDL="""
CREATE TABLE IF NOT EXISTS itbs_opportunity_review_batch(
 id TEXT PRIMARY KEY, payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64), payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS itbs_opportunity_review(
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES itbs_opportunity_review_batch(id),
 opportunity_id TEXT NOT NULL REFERENCES opportunity(id),
 observed_date TEXT NOT NULL, source_id TEXT NOT NULL REFERENCES etbs_source(id),
 route TEXT NOT NULL, access TEXT NOT NULL, payload_json TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64),
 UNIQUE(opportunity_id,observed_date)
);
CREATE INDEX IF NOT EXISTS itbs_review_history ON itbs_opportunity_review(opportunity_id,observed_date);
CREATE TRIGGER IF NOT EXISTS itbs_review_no_update BEFORE UPDATE ON itbs_opportunity_review BEGIN SELECT RAISE(ABORT,'IMMUTABLE_REVIEW'); END;
CREATE TRIGGER IF NOT EXISTS itbs_review_no_delete BEFORE DELETE ON itbs_opportunity_review BEGIN SELECT RAISE(ABORT,'IMMUTABLE_REVIEW'); END;
CREATE TRIGGER IF NOT EXISTS itbs_review_batch_no_update BEFORE UPDATE ON itbs_opportunity_review_batch BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BATCH'); END;
CREATE TRIGGER IF NOT EXISTS itbs_review_batch_no_delete BEFORE DELETE ON itbs_opportunity_review_batch BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BATCH'); END;
"""
def canon(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x):
    return hashlib.sha256(canon(x).encode()).hexdigest()
def check_id(x):
    if not isinstance(x,str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,120}",x):raise ValueError("ID")
def validate(doc):
    if set(doc)!={"schema","batch_id","observations"} or doc["schema"]!="432-opportunity-review/1":raise ValueError("SCHEMA")
    check_id(doc["batch_id"])
    if type(doc["observations"]) is not list or not 1<=len(doc["observations"])<=500:raise ValueError("BATCH_SIZE")
    seen=set()
    for r in doc["observations"]:
        if set(r)!={"opportunity_id","url","access","event_label","route","observation","next_action","observed_date","fee_minor","accepted"}:raise ValueError("FIELDS")
        check_id(r["opportunity_id"])
        date=dt.date.fromisoformat(r["observed_date"])
        if date.isoformat()!=r["observed_date"]:raise ValueError("DATE")
        key=(r["opportunity_id"],date)
        if key in seen:raise ValueError("DUPLICATE_DAY")
        seen.add(key)
        p=urlsplit(r["url"])
        if p.scheme!="https" or not p.hostname or p.username or p.password:raise ValueError("URL")
        if r["access"] not in ACCESS or r["route"] not in ROUTES:raise ValueError("ENUM")
        if r["access"] in ("index_only","unavailable") and r["route"]!="source_recheck":raise ValueError("INSUFFICIENT_SOURCE")
        if r["fee_minor"] is not None or r["accepted"] is not False:raise ValueError("NO_PROMOTION")
        if r["event_label"] is not None and (not isinstance(r["event_label"],str) or not r["event_label"].strip()):raise ValueError("EVENT")
        for k in ("observation","next_action"):
            if not isinstance(r[k],str) or not 1<=len(r[k].strip())<=2000:raise ValueError("NOTE")
    return doc
def load(c,doc):
    validate(doc)
    if c.in_transaction:raise ValueError("ACTIVE_TRANSACTION")
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(DDL)
    bid=doc["batch_id"]; payload=canon(doc); sha=digest(doc)
    with c:
        old=c.execute("SELECT payload_sha256,payload_json FROM itbs_opportunity_review_batch WHERE id=?",(bid,)).fetchone()
        if old is not None:
            if tuple(old)!=(sha,payload):raise ValueError("BATCH_CONFLICT")
            return summary(c)
        c.execute("INSERT INTO itbs_opportunity_review_batch VALUES(?,?,?)",(bid,sha,payload))
        for r in doc["observations"]:
            oid=r["opportunity_id"]; date=r["observed_date"]; rid=oid+":"+date; rowsha=digest(r)
            existing=c.execute("SELECT payload_sha256 FROM itbs_opportunity_review WHERE id=?",(rid,)).fetchone()
            if existing is not None:
                if existing[0]!=rowsha:raise ValueError("DAY_CONFLICT")
                continue
            sid="opportunity-review:"+rid
            c.execute("INSERT INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"public_review_attempt",r["url"],date,"link_reference"))
            c.execute("INSERT INTO itbs_opportunity_review VALUES(?,?,?,?,?,?,?,?,?)",(rid,bid,oid,date,sid,r["route"],r["access"],canon(r),rowsha))
    return summary(c)
def latest(c,as_of):
    if type(as_of) is not dt.date:raise ValueError("AS_OF")
    rows=c.execute("""SELECT r.payload_json FROM itbs_opportunity_review r
       WHERE observed_date<=? AND NOT EXISTS(SELECT 1 FROM itbs_opportunity_review n WHERE n.opportunity_id=r.opportunity_id AND n.observed_date>r.observed_date AND n.observed_date<=?)
       ORDER BY r.opportunity_id""",(as_of.isoformat(),as_of.isoformat()))
    return [json.loads(r[0]) for r in rows]
def summary(c):
    return {"batches":c.execute("SELECT count(*) FROM itbs_opportunity_review_batch").fetchone()[0],
            "revisions":c.execute("SELECT count(*) FROM itbs_opportunity_review").fetchone()[0],
            "reviewed_opportunities":c.execute("SELECT count(DISTINCT opportunity_id) FROM itbs_opportunity_review").fetchone()[0]}
def report(c,as_of):
    rows=latest(c,as_of)
    return {"as_of":as_of.isoformat(),"routes":{k:sum(r["route"]==k for r in rows) for k in sorted(ROUTES)},
            "access":{k:sum(r["access"]==k for r in rows) for k in sorted(ACCESS)},
            "records":rows,"qualified_bookings":0,"scope":"latest dated source review only; no booking acceptance or financial terms"}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",required=True,type=Path);p.add_argument("--file",type=Path,default=ROOT/FILE);p.add_argument("--as-of")
    a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    if a.as_of:
        with sqlite3.connect(a.db.resolve().as_uri()+"?mode=ro",uri=True) as c:
            c.execute("PRAGMA query_only=ON"); print(json.dumps(report(c,dt.date.fromisoformat(a.as_of)),ensure_ascii=False,indent=2))
    else:
        with sqlite3.connect(a.db) as c: print(json.dumps(load(c,json.loads(a.file.read_text(encoding="utf-8")))))
