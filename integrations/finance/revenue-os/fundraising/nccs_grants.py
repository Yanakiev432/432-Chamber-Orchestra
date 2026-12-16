"""NCCS efilepf v3.1 grant-paid discovery, not current eligibility or bank receipts."""
import argparse,csv,hashlib,json,re,sqlite3
from pathlib import Path
from datetime import date
from decimal import Decimal
from collections import Counter,defaultdict
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot
BASE="https://nccs-efile.s3.us-east-1.amazonaws.com/public/efilepf_v3_1/"
YEAR=2025
PREFIX="PF_15_G_PAID_"
PAT=re.compile(r"\b(?:orchestra(?:s)?|orchestral|philharmonic|symphony|symphonic|string quartet|chamber music|classical music)\b",re.I)
SCHEMA_N="""
CREATE TABLE IF NOT EXISTS nccs_paid_grant(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), row_number INTEGER NOT NULL,
 header_snapshot_id TEXT NOT NULL REFERENCES snapshot(id),
 object_id TEXT NOT NULL, table_id TEXT NOT NULL, funder_ein TEXT NOT NULL,
 funder_name TEXT NOT NULL, recipient_name TEXT NOT NULL, recipient_country_raw TEXT,
 purpose TEXT, period_start TEXT NOT NULL, period_end TEXT NOT NULL,
 reported_paid_usd TEXT NOT NULL, match_basis TEXT NOT NULL
 CHECK(match_basis IN ('recipient_name','purpose_only')),
 filing_state TEXT NOT NULL CHECK(filing_state IN ('single_full_return','review_required')),
 source_url TEXT NOT NULL, PRIMARY KEY(snapshot_id,row_number));
CREATE INDEX IF NOT EXISTS nccs_paid_ein ON nccs_paid_grant(funder_ein);
CREATE INDEX IF NOT EXISTS nccs_paid_key ON nccs_paid_grant(snapshot_id,object_id,table_id);
CREATE TABLE IF NOT EXISTS nccs_import_receipt(
 snapshot_id TEXT PRIMARY KEY REFERENCES snapshot(id),
 header_snapshot_id TEXT NOT NULL REFERENCES snapshot(id), stats_json TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS nccs_paid_reviewable AS
 SELECT g.* FROM nccs_paid_grant g WHERE filing_state='single_full_return'
 AND NOT EXISTS(SELECT 1 FROM nccs_paid_grant h WHERE h.snapshot_id=g.snapshot_id
 AND h.object_id=g.object_id AND h.table_id=g.table_id AND h.row_number<>g.row_number);
"""
def filename(t):
    if t not in ('T00','T01'):raise ValueError("TABLE")
    return f"PF-P15-{t}-SUPPLEMENTARY-INFO-GRANT-PAID-{YEAR}.CSV"
def hashfile(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def frozen(path,t):
    p=Path(path);sha=hashfile(p)
    if p.name!=filename(t)+"-"+sha+".csv":raise ValueError("FROZEN_HASH")
    return sha
def read(path,fields):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        r=csv.DictReader(f)
        if not r.fieldnames or len(set(r.fieldnames))!=len(r.fieldnames) or not fields<=set(r.fieldnames):raise ValueError("HEADER")
        for i,row in enumerate(r,1):
            if None in row or any(v is None for v in row.values()):raise ValueError("WIDTH")
            yield i,row
COMMON=set("OBJECTID ORG_EIN ORG_NAME_L1 ORG_NAME_L2 RETURN_AMENDED_X RETURN_GROUP_X RETURN_PARTIAL_X RETURN_TYPE TAX_PERIOD_BEGIN_DATE TAX_PERIOD_END_DATE TAX_YEAR URL".split())
DETAIL=COMMON|{"TABLE_ID",*[PREFIX+x for x in ("RECIP_NAME_ORG_L1","RECIP_NAME_ORG_L2","RECIP_NAME_PERS","RECIP_ADDR_CNTR","PURPOSE","AMT")]}
def filing(r):
    ein=r["ORG_EIN"];oid=r["OBJECTID"];start=r["TAX_PERIOD_BEGIN_DATE"];end=r["TAX_PERIOD_END_DATE"]
    if not re.fullmatch(r"[0-9]{9}",ein) or not re.fullmatch(r"OID-[0-9]{18}",oid):raise ValueError("FILING_ID")
    if r["RETURN_TYPE"]!="990PF" or r["TAX_YEAR"]!=str(YEAR) or date.fromisoformat(start)>date.fromisoformat(end):raise ValueError("FILING_PERIOD")
    full=all(r[k]=="FALSE" for k in ("RETURN_AMENDED_X","RETURN_GROUP_X","RETURN_PARTIAL_X"))
    return oid,(ein,start,end),full
def headers(path):
    byid={};periods=defaultdict(set);n=0
    for i,r in read(path,COMMON):
        n=i
        try:oid,key,full=filing(r)
        except (ValueError,TypeError):continue
        value=(key,full)
        if oid in byid and byid[oid]!=value:raise ValueError("HEADER_CONFLICT")
        byid[oid]=value;periods[key].add(oid)
    return n,byid,periods
def money(s):
    if not re.fullmatch(r"[0-9]{1,18}(?:\.[0-9]{1,2})?",s):raise ValueError("AMOUNT")
    return format(Decimal(s),"f")
def text(r,*keys):
    return " ".join(r[k].strip() for k in keys if r[k].strip())[:1000]
def select(r,byid,periods):
    recipient=text(r,PREFIX+"RECIP_NAME_ORG_L1",PREFIX+"RECIP_NAME_ORG_L2")
    purpose=r[PREFIX+"PURPOSE"].strip()[:2000]
    if not recipient or r[PREFIX+"RECIP_NAME_PERS"].strip():return None,"not_org"
    basis="recipient_name" if PAT.search(recipient) else "purpose_only" if PAT.search(purpose) else None
    if not basis:return None,"not_music"
    try:
        oid,key,full=filing(r);ein,start,end=key
        if not re.fullmatch(r"TID-[0-9]{3}-[0-9]{3}-[0-9]{3}",r["TABLE_ID"]):raise ValueError("TABLE_ID")
        paid=money(r[PREFIX+"AMT"]);name=text(r,"ORG_NAME_L1","ORG_NAME_L2")
        if not name:raise ValueError("NAME")
        u=r["URL"]
        expected=oid[4:]+"_public.xml"
        if not (u.startswith("https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/") or u.startswith("https://nccs-efile.s3.us-east-1.amazonaws.com/xml2/v2_3_patch/") or u.startswith("https://apps.irs.gov/") or u.startswith("https://s3.amazonaws.com/irs-form-990/")) or not u.endswith("/"+expected):raise ValueError("XML_URL")
    except (ValueError,TypeError):return None,"invalid_selected"
    state="single_full_return" if full and byid.get(oid)==(key,full) and periods.get(key)=={oid} else "review_required"
    return (oid,r["TABLE_ID"],ein,name,recipient,r[PREFIX+"RECIP_ADDR_CNTR"].strip()[:10] or None,purpose or None,start,end,paid,basis,state,u),"selected"
def ingest(c,header,detail):
    hs=frozen(header,"T00");ds=frozen(detail,"T01")
    sid="nccs_efilepf_v3_1_paid_2025:"+ds
    existing=c.execute("SELECT stats_json,header_snapshot_id FROM nccs_import_receipt WHERE snapshot_id=?",(sid,)).fetchone()
    if existing:
        if existing[1]!="nccs_efilepf_v3_1_header_2025:"+hs:raise ValueError("HEADER_REPLAY")
        return json.loads(existing[0])
    if c.execute("SELECT 1 FROM nccs_import_receipt LIMIT 1").fetchone():raise ValueError("DATASET_VERSION_REVIEW")
    hn,byid,periods=headers(header)
    counts=Counter();chosen=[];n=0
    for i,r in read(detail,DETAIL):
        n=i
        v,reason=select(r,byid,periods);counts[reason]+=1
        if v:
            chosen.append((i,v))
            if len(chosen)>100000:raise ValueError("PROJECTION_LIMIT")
    with c:
        hid,_=begin_snapshot(c,"nccs_efilepf_v3_1_header_2025",hs,hn)
        sid,new=begin_snapshot(c,"nccs_efilepf_v3_1_paid_2025",ds,n)
        if not new:raise ValueError("INCOMPLETE_RECEIPT")
        for i,v in chosen:c.execute("INSERT INTO nccs_paid_grant VALUES("+",".join("?" for _ in range(16))+")",(sid,i,hid,*v))
        q=c.execute("SELECT count(*),count(DISTINCT funder_ein) FROM nccs_paid_reviewable WHERE snapshot_id=?",(sid,)).fetchone()
        stats={"header_rows":hn,"source_rows":n,"row_dispositions":dict(counts),"selected":len(chosen),
            "reviewable_rows":q[0],"reviewable_funders":q[1],
            "name_matches":sum(v[-3]=="recipient_name" for _,v in chosen),
            "purpose_only_matches":sum(v[-3]=="purpose_only" for _,v in chosen),
            "existing_irs_funder_matches":c.execute("SELECT count(DISTINCT g.funder_ein) FROM nccs_paid_grant g JOIN entity e ON e.jurisdiction='US' AND e.scheme='EIN' AND e.identifier=g.funder_ein WHERE g.snapshot_id=?",(sid,)).fetchone()[0],
            "source_sha256":ds,"header_sha256":hs,"tax_year":YEAR,"qualified_opportunities":0}
        c.execute("INSERT INTO nccs_import_receipt VALUES(?,?,?)",(sid,hid,json.dumps(stats,sort_keys=True)))
    return stats
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True);p.add_argument("--header",type=Path,required=True);p.add_argument("--detail",type=Path,required=True);a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_N);print(json.dumps(ingest(c,a.header,a.detail),indent=2))
