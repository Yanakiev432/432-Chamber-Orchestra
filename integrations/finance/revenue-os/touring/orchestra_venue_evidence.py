"""Import independently sourced venue/peer observations without upgrading booking status."""
import datetime as dt
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
FILE = "orchestra_venue_evidence_20261218.json"
DDL = """
CREATE TABLE IF NOT EXISTS itbs_contemporary_peer_evidence (
 id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES etbs_source(id),
 payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64)
);
CREATE TABLE IF NOT EXISTS itbs_venue_qualification_evidence (
 venue_id TEXT PRIMARY KEY REFERENCES etbs_venue(id),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL CHECK(length(payload_sha256)=64)
);
"""
def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()
def url(value):
    p = urlsplit(value)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("INVALID_SOURCE_URL")
    return value
def check_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}",value):
        raise ValueError("INVALID_ID")
    return value
def validate(doc):
    if doc["schema"] != "432-touring-evidence-batch/1": raise ValueError("SCHEMA")
    check_id(doc["batch_id"])
    observed = dt.date.fromisoformat(doc["observed_date"])
    for kind in ("peers","venues"):
        ids=set()
        for row in doc[kind]:
            rid=check_id(row["id"])
            if rid in ids: raise ValueError("DUPLICATE_ID")
            ids.add(rid)
            if dt.date.fromisoformat(row["observed_date"]) != observed: raise ValueError("DATE_MISMATCH")
            if row["access"] not in ("official_page_text","indexed_official_page"): raise ValueError("ACCESS")
            if not row["name"].strip(): raise ValueError("NAME")
            if kind=="peers":
                url(row["url"])
                if row["evidence_type"] not in ("official_self_description","official_announced_programme"): raise ValueError("EVIDENCE_TYPE")
                for key in ("observation","hypothesis","limitation"):
                    if not row[key].strip(): raise ValueError("MISSING_CONTEXT")
                continue
            url(row["source"]); url(row["channel"])
            for link in row["secondary"]: url(link)
            if row["qualification"]!="identity_and_public_activity_only" or row["booking_state"]!="research_only": raise ValueError("UNAUTHORIZED_PROMOTION")
            if any(row[key] is not None for key in ("fee_minor","stage_width_m","stage_depth_m")): raise ValueError("UNSUPPORTED_TERMS")
            cap=row["capacity"]
            if cap is not None and (type(cap) is not int or cap<=0 or not row["capacity_basis"]): raise ValueError("CAPACITY")
            if cap is None and row["capacity_basis"] is not None: raise ValueError("CAPACITY_BASIS")
            if bool(row["organization_id"]) != bool(row["relationship"]): raise ValueError("ORG_LINK")
            if not row["address"] or not row["city"]: raise ValueError("ADDRESS")
            if row["route"] not in ("promoter_application_and_separate_hire","promoter_application","venue_hire","programmer_inquiry_unverified"): raise ValueError("ROUTE")
    return doc
def source(c, row, kind):
    locator=row["url"] if kind=="peer" else row["source"]
    sid="official-432-"+kind+"-"+row["id"]+"-"+row["observed_date"]
    vals=(sid,"official_web_metadata",locator,row["observed_date"],None,"public_facts_only",None)
    old=c.execute("SELECT id,source_kind,locator,observed_at,edition,license_status,sha256 FROM etbs_source WHERE id=?",(sid,)).fetchone()
    if old is None:
        c.execute("INSERT INTO etbs_source VALUES(?,?,?,?,?,?,?)",vals)
    elif tuple(old)!=vals: raise ValueError("SOURCE_ID_CONFLICT")
    return sid
def insert_immutable(c, table, keycol, key, sid, row):
    vals=(key,sid,canonical(row),digest(row))
    old=c.execute(f"SELECT {keycol},source_id,payload_json,payload_sha256 FROM {table} WHERE {keycol}=?",(key,)).fetchone()
    if old is None: c.execute(f"INSERT INTO {table} VALUES(?,?,?,?)",vals)
    elif tuple(old)!=vals: raise ValueError("OBSERVATION_CONFLICT")
def load(c, doc):
    validate(doc)
    if c.in_transaction: raise ValueError("ACTIVE_TRANSACTION")
    c.execute("PRAGMA foreign_keys=ON")
    # DDL is additive and idempotent. Batch writes are a separate atomic transaction.
    c.executescript(DDL)
    with c:
        for row in doc["peers"]:
            sid=source(c,row,"peer")
            insert_immutable(c,"itbs_contemporary_peer_evidence","id",row["id"],sid,row)
        for row in doc["venues"]:
            sid=source(c,row,"venue")
            vals=(row["id"],row["country"],row["name"],row["category"],row["address"],row["city"],row["capacity"],sid,"official_verified")
            old=c.execute("SELECT id,country_code,native_name,category,address,locality_label,capacity,source_id,evidence_state FROM etbs_venue WHERE id=?",(row["id"],)).fetchone()
            if old is None:
                c.execute("INSERT INTO etbs_venue(id,country_code,native_name,category,address,locality_label,capacity,source_id,evidence_state) VALUES(?,?,?,?,?,?,?,?,?)",vals)
            elif tuple(old)!=vals: raise ValueError("VENUE_ID_CONFLICT")
            insert_immutable(c,"itbs_venue_qualification_evidence","venue_id",row["id"],sid,row)
            if row["organization_id"]:
                c.execute("INSERT OR IGNORE INTO etbs_venue_org(venue_id,org_id,role,source_id) VALUES(?,?,?,?)",(row["id"],row["organization_id"],row["relationship"],sid))
    return summary(c)
def summary(c):
    return {"contemporary_peer_profiles":c.execute("SELECT count(*) FROM itbs_contemporary_peer_evidence").fetchone()[0],
            "official_identity_profiles":c.execute("SELECT count(*) FROM itbs_venue_qualification_evidence").fetchone()[0],
            "known_published_capacity":c.execute("SELECT count(*) FROM etbs_venue v JOIN itbs_venue_qualification_evidence q ON q.venue_id=v.id WHERE v.capacity IS NOT NULL").fetchone()[0],
            "confirmed_bookings":c.execute("SELECT count(*) FROM opportunity WHERE booking_status='confirmed'").fetchone()[0],
            "scope":"identity and public activity only; no confirmed acceptance, fees or suitability for 432"}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True,type=Path)
    a=p.parse_args()
    if not a.db.is_file(): raise SystemExit("EXISTING_DB_REQUIRED")
    with sqlite3.connect(a.db) as c:
        print(json.dumps(load(c,json.loads((ROOT/FILE).read_text(encoding="utf-8"))),ensure_ascii=False))
