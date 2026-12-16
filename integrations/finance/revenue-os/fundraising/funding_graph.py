"""Funding-first staging: publisher awards, not bank receipts or promises."""
import argparse,hashlib,json,re,sqlite3
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation
from contextlib import closing
from urllib.parse import quote
from registry import connect,SCHEMA,begin_snapshot,txt
from international import fetch
ROOT=Path(__file__).resolve().parent
BASE="https://api.threesixtygiving.org/api/v1/org/"
PEERS={
"GB-CHC-226894":("English Chamber Orchestra","chamber"),
"GB-SC-SC015039":("Scottish Chamber Orchestra","chamber"),
"GB-CHC-289294":("Academy of St Martin in the Fields","chamber"),
"GB-CHC-295329":("Orchestra of the Age of Enlightenment","historical_performance"),
"GB-CHC-286818":("City of London Sinfonia","chamber"),
"GB-CHC-238045":("London Philharmonic Orchestra","orchestral_reference")}
LICENSES={"https://creativecommons.org/licenses/by/4.0/","https://creativecommons.org/licenses/by-sa/4.0/","https://creativecommons.org/publicdomain/zero/1.0/","http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/","https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"}
SCREENINGS=[
("GB-CHC-1081766","closed","https://foylefoundation.org.uk/","Closure December 2025; voluntary liquidation 9 June 2026."),
("GB-CHC-230260","ineligible","https://garfieldweston.org/for-grant-applicants/eligibility-quiz/","UK charity requirements; activity must be in UK or UK Overseas Territories."),
("GB-SC-SC003133","ineligible","https://www.gannochytrust.org.uk/our-grants/applying-for-grant-funding/","Scotland-specific grant criteria; direct Bulgaria-based project outside scope.")]
SCOPE="432_BG_direct_domestic_grant"
SCHEMA_G="""
CREATE TABLE IF NOT EXISTS funding_peer(
 org_id TEXT PRIMARY KEY, name TEXT NOT NULL, peer_kind TEXT NOT NULL, source_url TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS funding_peer_alias(
 org_id TEXT NOT NULL REFERENCES funding_peer(org_id), alias_id TEXT NOT NULL,
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id),
 PRIMARY KEY(org_id,alias_id,snapshot_id), CHECK(org_id<>alias_id));
CREATE TABLE IF NOT EXISTS grant_observation(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), row_number INTEGER NOT NULL,
 source_system TEXT NOT NULL, external_id TEXT NOT NULL, content_sha256 TEXT NOT NULL,
 funder_id TEXT NOT NULL, funder_name TEXT NOT NULL, recipient_id TEXT NOT NULL REFERENCES funding_peer(org_id),
 recipient_name TEXT NOT NULL, raw_funder_id TEXT NOT NULL, raw_recipient_id TEXT NOT NULL,
 award_date TEXT NOT NULL, currency TEXT NOT NULL, amount_awarded TEXT NOT NULL,
 amount_disbursed TEXT, title TEXT NOT NULL, publisher_id TEXT NOT NULL,
 license_url TEXT NOT NULL, source_url TEXT NOT NULL,
 PRIMARY KEY(snapshot_id,row_number), UNIQUE(snapshot_id,source_system,external_id));
CREATE INDEX IF NOT EXISTS grant_external ON grant_observation(source_system,external_id);
CREATE INDEX IF NOT EXISTS grant_funder ON grant_observation(funder_id,award_date);
CREATE TABLE IF NOT EXISTS grant_screening(
 funder_id TEXT NOT NULL, scope TEXT NOT NULL, checked_on TEXT NOT NULL, expires_on TEXT NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('closed','ineligible','unknown')),
 source_url TEXT NOT NULL, reason TEXT NOT NULL,
 PRIMARY KEY(funder_id,scope,checked_on), CHECK(expires_on>=checked_on));
DROP VIEW IF EXISTS grant_unique;
DROP VIEW IF EXISTS grant_conflict;
CREATE VIEW grant_conflict AS SELECT source_system,external_id
 FROM grant_observation GROUP BY source_system,external_id HAVING count(DISTINCT content_sha256)>1
 UNION SELECT source_system,external_id FROM grant_observation g WHERE EXISTS(SELECT 1 FROM grant_observation h WHERE h.source_system=g.source_system AND rtrim(h.external_id)=rtrim(g.external_id) AND h.external_id<>g.external_id);
CREATE VIEW grant_unique AS SELECT g.* FROM grant_observation g
 WHERE NOT EXISTS(SELECT 1 FROM grant_conflict x WHERE x.source_system=g.source_system AND x.external_id=g.external_id)
 AND NOT EXISTS(SELECT 1 FROM grant_observation h WHERE h.source_system=g.source_system AND h.external_id=g.external_id
 AND (h.snapshot_id<g.snapshot_id OR (h.snapshot_id=g.snapshot_id AND h.row_number<g.row_number)));
"""
def ident(s):
    if not isinstance(s,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,299}",s):raise ValueError("IDENTIFIER")
    return s
def grant_ident(s):
    if not isinstance(s,str) or len(s)>300:raise ValueError("GRANT_IDENTIFIER")
    ident(s.rstrip(" "))
    return s
def required_text(s):
    if not isinstance(s,str) or not s.strip() or len(s)>4000:raise ValueError("TEXT")
    return s.strip()
def amount(v):
    if isinstance(v,bool) or not isinstance(v,(int,Decimal)):raise ValueError("AMOUNT_TYPE")
    d=Decimal(v)
    if not d.is_finite() or d<0 or d>=Decimal("1e18") or d.as_tuple().exponent < -6:raise ValueError("AMOUNT_BOUND")
    return format(d.normalize(),"f")
def award_day(s):
    if not isinstance(s,str):raise ValueError("DATE")
    if len(s)==10:return date.fromisoformat(s).isoformat()
    return datetime.fromisoformat(s.replace("Z","+00:00")).date().isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def single(xs):
    if not isinstance(xs,list) or len(xs)!=1:raise ValueError("MULTIPARTY_REVIEW")
    return xs[0]
def url(peer):
    if peer not in PEERS:raise ValueError("PEER")
    return BASE+peer+"/grants_received/?limit=100"
def parse(data,peer,aliases=()):
    url(peer)
    d=json.loads(data,parse_float=Decimal)
    rows=d["results"]
    if type(d["count"]) is not int or d["count"]!=len(rows) or d["next"] is not None or d["previous"] is not None or len(rows)>100:raise ValueError("INCOMPLETE_PAGE")
    result=[];seen={}
    for i,r in enumerate(rows,1):
        a=r["data"];gid=grant_ident(a["id"])
        if r["grant_id"]!=gid:raise ValueError("GRANT_ID")
        f=single(a["fundingOrganization"]);t=single(a["recipientOrganization"])
        fid=ident(single(r["funders"])["org_id"]);rid=ident(single(r["recipients"])["org_id"])
        if rid!=peer and rid not in aliases:raise ValueError("RECIPIENT")
        if rid!=peer and t["id"]!=rid:raise ValueError("RECIPIENT_ALIAS_MISMATCH")
        license=r["data_license"]["url"]
        if license not in LICENSES:raise ValueError("LICENSE")
        cur=a["currency"]
        if not isinstance(cur,str) or not re.fullmatch(r"[A-Z]{3}",cur):raise ValueError("CURRENCY")
        awarded=amount(a["amountAwarded"]);paid=None if a.get("amountDisbursed") is None else amount(a["amountDisbursed"])
        # Canonical API org IDs are source assertions, not a local legal entity merge.
        values=(fid,required_text(f["name"]),peer,required_text(t["name"]),ident(f["id"]),ident(t["id"]),
            award_day(a["awardDate"]),cur,awarded,paid,required_text(a["title"]),ident(r["publisher"]["org_id"]),license)
        content=sha(json.dumps(values,ensure_ascii=False,separators=(",",":")).encode())
        if gid in seen:
            if seen[gid]!=content:raise ValueError("CONFLICTING_DUPLICATE_IN_PAGE")
            continue
        seen[gid]=content
        result.append((i,"360giving",gid,content,*values,"https://grantnav.threesixtygiving.org/grant/"+quote(gid,safe="")))
    return result
def parse_org(data,peer):
    d=json.loads(data)
    if d.get('org_id')!=peer or d.get('self')!=BASE+peer+'/':raise ValueError('PEER_ORG')
    aliases=d.get('linked_orgs',[])
    if not isinstance(aliases,list):raise ValueError('ALIASES')
    keys={ident(x['org_id']) for x in aliases}
    if peer in keys:keys.remove(peer)
    return keys
def ingest(c,peer,data,org_data=None):
    aliases=parse_org(org_data,peer) if org_data is not None else set()
    rows=parse(data,peer,aliases)
    with c:
        sid,new=begin_snapshot(c,"360giving_"+peer,sha(data),json.loads(data)["count"])
        name,kind=PEERS[peer]
        c.execute("INSERT OR IGNORE INTO funding_peer VALUES(?,?,?,?)",(peer,name,kind,"https://grantnav.threesixtygiving.org/org/"+peer))
        if org_data is not None:
            org_sid,_=begin_snapshot(c,"360giving_org_"+peer,sha(org_data),1)
            for alias in aliases:c.execute("INSERT OR IGNORE INTO funding_peer_alias VALUES(?,?,?)",(peer,alias,org_sid))
        if not new:return sid
        for r in rows:c.execute("INSERT INTO grant_observation VALUES("+",".join("?" for _ in range(19))+")",(sid,*r))
    return sid
def seed_screening(c):
    checked=date(2026,12,16);expires=checked+timedelta(days=30)
    with c:
        for fid,decision,url,reason in SCREENINGS:
            c.execute("INSERT OR IGNORE INTO grant_screening VALUES(?,?,?,?,?,?,?)",(fid,SCOPE,checked.isoformat(),expires.isoformat(),decision,url,reason))
def decision(c,fid,asof):
    day=date.fromisoformat(asof).isoformat()
    r=c.execute("SELECT decision,expires_on FROM grant_screening WHERE funder_id=? AND scope=? AND checked_on<=? ORDER BY checked_on DESC LIMIT 1",(fid,SCOPE,day)).fetchone()
    return r[0] if r and r[1]>=day else "unknown"
def report(c,asof):
    date.fromisoformat(asof)
    rows=c.execute("SELECT funder_id,recipient_id,award_date,currency,amount_awarded,amount_disbursed FROM grant_unique").fetchall()
    totals={};funders={};status={}
    for fid,rid,day,cur,a,p in rows:
        totals[cur]=totals.get(cur,Decimal(0))+Decimal(a)
        funders.setdefault(fid,set()).add(rid)
    for fid in funders:
        s=decision(c,fid,asof);status[s]=status.get(s,0)+1
    return {"peer_count":c.execute("SELECT count(*) FROM funding_peer").fetchone()[0],
        "peer_alias_evidence":c.execute("SELECT count(*) FROM funding_peer_alias").fetchone()[0],
        "observations":c.execute("SELECT count(*) FROM grant_observation").fetchone()[0],
        "unique_nonconflicting_awards":len(rows),"conflicting_awards":c.execute("SELECT count(*) FROM grant_conflict").fetchone()[0],
        "funders":len(funders),"repeat_peer_funders":sum(len(x)>1 for x in funders.values()),
        "awarded_by_currency":{k:str(v) for k,v in sorted(totals.items())},
        "disbursed_known_count":sum(r[5] is not None for r in rows),"screening_as_of":asof,
        "direct_bg_screening":status,"qualified_opportunities":0,"scope":"historical_awards_not_cash_or_eligibility"}
def run(c,rawdir):
    rawdir.mkdir(exist_ok=True,parents=True)
    for peer in PEERS:
        org_data=fetch(BASE+peer+"/");aliases=parse_org(org_data,peer)
        data=fetch(url(peer));rows=parse(data,peer,aliases)
        op=rawdir/("360giving_org_"+peer+"-"+sha(org_data)+".json")
        if not op.exists():op.write_bytes(org_data)
        if op.read_bytes()!=org_data:raise ValueError("RAW_ORG_HASH")
        p=rawdir/("360giving_"+peer+"-"+sha(data)+".json")
        if not p.exists():p.write_bytes(data)
        if p.read_bytes()!=data:raise ValueError("RAW_HASH")
        sid=ingest(c,peer,data,org_data)
        if ingest(c,peer,data,org_data)!=sid:raise ValueError("REPLAY")
        print(peer,len(rows),flush=True)
    seed_screening(c)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True);p.add_argument("--fetch",action="store_true");p.add_argument("--as-of",required=True)
    a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_G)
        if a.fetch:run(c,a.db.parent/"raw")
        print(json.dumps(report(c,a.as_of),indent=2))
