"""IRS EO BMF discovery, not proof of giving or current grant eligibility."""
import argparse,csv,hashlib,io,json,re,urllib.request
from datetime import datetime,timezone
from pathlib import Path
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot,txt
from international import NoRedirect
# Fixed source files verified on the official IRS EO BMF download page.
REGIONS={"dc":"https://www.irs.gov/pub/irs-soi/eo_dc.csv",
         "xx":"https://www.irs.gov/pub/irs-soi/eo_xx.csv",
         "ny":"https://www.irs.gov/pub/irs-soi/eo_ny.csv"}
SOURCE_PAGE="https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf"
SCHEMA_IRS="""
CREATE TABLE IF NOT EXISTS irs_bmf_candidate(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), row_number INTEGER NOT NULL,
 jurisdiction TEXT NOT NULL CHECK(jurisdiction='US'), scheme TEXT NOT NULL CHECK(scheme='EIN'),
 identifier TEXT NOT NULL, organization TEXT NOT NULL, filing_region TEXT NOT NULL,
 ntee TEXT NOT NULL, candidate_kind TEXT NOT NULL CHECK(candidate_kind IN
 ('grantmaker_discovery','arts_fundraising_discovery','music_partner_discovery')),
 foundation_code TEXT, status_code TEXT, tax_period_raw TEXT,
 assets_raw TEXT, income_raw TEXT, revenue_raw TEXT,
 source_url TEXT NOT NULL, source_modified TEXT,
 PRIMARY KEY(snapshot_id,row_number),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES entity(jurisdiction,scheme,identifier));
"""
GRANTS={"T20","T21","T22","T30","T31","T70"}
ARTS_SUPPORT={"A12","A19"}
MUSIC_PARTNERS={"A60","A61","A68","A69","A6A","A6B","A6C","A6E","A90"}
MAX_BYTES=60*1024*1024
def classify(code):
    code=code[:3]
    if code in GRANTS:return "grantmaker_discovery"
    if code in ARTS_SUPPORT:return "arts_fundraising_discovery"
    if code in MUSIC_PARTNERS:return "music_partner_discovery"
    return None
def download(region):
    u=REGIONS[region]
    req=urllib.request.Request(u,headers={"User-Agent":"432-GFI-research/0.2","Accept":"text/csv"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as res:
        data=res.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES:raise ValueError("SIZE_LIMIT")
        return data,res.headers.get("Last-Modified")
def parse(data,region,modified):
    if region not in REGIONS:raise ValueError("REGION")
    # EO CSV can contain non-UTF8 legacy bytes. Decode strictly, retain hash of original.
    try:s=data.decode("utf-8-sig")
    except UnicodeDecodeError:s=data.decode("cp1252")
    reader=csv.DictReader(io.StringIO(s,newline=""))
    required={"EIN","NAME","SUBSECTION","FOUNDATION","STATUS","TAX_PERIOD","ASSET_AMT","INCOME_AMT","REVENUE_AMT","NTEE_CD"}
    if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or not required<=set(reader.fieldnames):raise ValueError("IRS_HEADER")
    count=0;rows=[];seen=set()
    for i,r in enumerate(reader,1):
        count=i
        if None in r or any(v is None for v in r.values()):raise ValueError("CSV_WIDTH")
        if r["SUBSECTION"].strip() not in ("3","03"):continue
        ntee=r["NTEE_CD"].strip().upper();kind=classify(ntee)
        if not kind:continue
        ein=r["EIN"].strip();name=txt(r["NAME"])
        if not re.fullmatch(r"[0-9]{9}",ein) or not name:raise ValueError("IRS_IDENTITY")
        if ein in seen:raise ValueError("IRS_DUPLICATE")
        seen.add(ein)
        # Amounts retained as source strings, not verified accounting facts. No addresses, trustee names or personal contacts.
        def amt(k):
            v=r[k].strip()
            if v and not re.fullmatch(r"-?[0-9]{1,20}",v):raise ValueError("IRS_AMOUNT")
            return v or None
        rows.append((i,"US","EIN",ein,name,region.upper(),ntee,kind,txt(r["FOUNDATION"]),txt(r["STATUS"]),txt(r["TAX_PERIOD"]),amt("ASSET_AMT"),amt("INCOME_AMT"),amt("REVENUE_AMT"),REGIONS[region],modified))
    return count,rows
def ingest(c,data,region,modified):
    n,rows=parse(data,region,modified);sha=hashlib.sha256(data).hexdigest()
    with c:
        sid,new=begin_snapshot(c,"irs_bmf_"+region,sha,n)
        if not new:return sid
        for r in rows:
            c.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?)",r[1:4])
            c.execute("INSERT INTO irs_bmf_candidate VALUES("+",".join("?" for _ in range(17))+")",(sid,*r))
    return sid
def summary(c,sid):
    return {"snapshot":dict(c.execute("SELECT source,sha256,row_count FROM snapshot WHERE id=?",(sid,)).fetchone()),
      "candidates":dict(c.execute("SELECT candidate_kind,count(*) FROM irs_bmf_candidate WHERE snapshot_id=? GROUP BY candidate_kind",(sid,)))}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True)
    p.add_argument("--region",choices=REGIONS,action="append",required=True);a=p.parse_args()
    if len(set(a.region))!=len(a.region) or len(a.region)>3:raise SystemExit("REGION_LIMIT")
    rawdir=a.db.parent/"raw";rawdir.mkdir(exist_ok=True,parents=True)
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_IRS)
        for k in a.region:
            data,modified=download(k);sha=hashlib.sha256(data).hexdigest()
            f=rawdir/("irs_bmf_"+k+"-"+sha+".csv")
            if not f.exists():f.write_bytes(data)
            if f.read_bytes()!=data:raise ValueError("RAW_HASH")
            sid=ingest(c,data,k,modified)
            if ingest(c,data,k,modified)!=sid:raise ValueError("REPLAY")
            print(json.dumps({**summary(c,sid),"last_modified":modified,"bytes":len(data)},ensure_ascii=True),flush=True)
if __name__=="__main__":main()
