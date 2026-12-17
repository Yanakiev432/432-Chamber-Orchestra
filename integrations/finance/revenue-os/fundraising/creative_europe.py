"""Frozen EC Creative Europe project data; project-level awards, not partner allocations."""
import argparse,csv,hashlib,json,re
from collections import Counter
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from datetime import date
from registry import connect,SCHEMA,begin_snapshot
from nccs_grants import hashfile
SOURCE="https://culture.ec.europa.eu/creative-europe/projects/projects-lists"
MONEY="EU Grant award in euros (This amount represents the grant awarded after the selection stage and is indicative. Please note that any changes made during or after the project's lifetime will not be reflected here.)"
PAT=re.compile(r"\b(?:orchestras?|orchestral|philharmonic|symphon(?:y|ic)|string quartets?|chamber music|classical music|orchestre|orchester|orquesta|orchestra|оркестър|камерна музика|musique de chambre|kammermusik)\b",re.I)
SCHEMA_E="""
CREATE TABLE IF NOT EXISTS ce_project(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), project_id TEXT NOT NULL,
 row_number INTEGER NOT NULL, title TEXT NOT NULL, strand TEXT NOT NULL, action TEXT,
 call_year INTEGER, start_date TEXT, end_date TEXT, project_status TEXT NOT NULL,
 indicative_award_eur TEXT, match_basis TEXT NOT NULL CHECK(match_basis IN ('title','summary','participant','bg_only')),
 bg_participation INTEGER NOT NULL CHECK(bg_participation IN (0,1)), source_url TEXT NOT NULL,
 PRIMARY KEY(snapshot_id,project_id),UNIQUE(snapshot_id,row_number));
CREATE TABLE IF NOT EXISTS ce_participant(
 snapshot_id TEXT NOT NULL, project_id TEXT NOT NULL, slot INTEGER NOT NULL CHECK(slot>=0),
 name TEXT NOT NULL, country TEXT, organisation_type TEXT,
 PRIMARY KEY(snapshot_id,project_id,slot),
 FOREIGN KEY(snapshot_id,project_id) REFERENCES ce_project(snapshot_id,project_id));
CREATE TABLE IF NOT EXISTS ce_receipt(
 snapshot_id TEXT PRIMARY KEY REFERENCES snapshot(id), stats_json TEXT NOT NULL);
"""
def amount(s):
    if not s.strip():return None
    if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,2})?",s):raise ValueError("AMOUNT")
    return format(Decimal(s),"f")
def day(s):
    return date.fromisoformat(s).isoformat() if s else None
def clean(s):return s.strip() or None
def project(r,nslots):
    pid=r["Project Number"].strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}",pid):raise ValueError("PROJECT_ID")
    title=r["Project Title"].strip()
    if not title:raise ValueError("TITLE")
    parties=[]
    for i in range(nslots+1):
        name,country,kind=(("Coordinator's name","Coordinator's country","Coordinator organisation type") if i==0 else (f"Partner {i} name",f"Partner {i} country",f"Partner {i} organisation type"))
        v=clean(r[name]);c=clean(r[country])
        if v:parties.append((i,v,c,clean(r[kind])))
    if not parties or parties[0][0]!=0:raise ValueError("COORDINATOR")
    bg=any(p[2]=="BG" for p in parties) or "BG" in [x.strip() for x in r["Participating countries"].split(",")]
    basis="title" if PAT.search(title) else "summary" if PAT.search(r["Project Summary"]) else "participant" if any(PAT.search(p[1]) for p in parties) else "bg_only" if bg else None
    if not basis:return None
    url=r["Results Platform Project Card"].strip()
    if url!="https://culture.ec.europa.eu/creative-europe/projects/search/details/"+pid:raise ValueError("SOURCE_URL")
    y=r["Call year"].strip();start=day(r["Start date"].strip());end=day(r["End date"].strip())
    if start and end and start>end:raise ValueError("DATES")
    return (pid,title,r["Sub-programme"],clean(r["Action"]),int(y) if y else None,start,end,r["Project Status"],amount(r[MONEY].strip()),basis,int(bg),url),parties
def ingest(c,path):
    path=Path(path);sha=hashfile(path)
    if path.name!="creative-europe-20261217-"+sha+".csv":raise ValueError("FROZEN_HASH")
    sid="creative_europe_20261217:"+sha
    existing=c.execute("SELECT stats_json FROM ce_receipt WHERE snapshot_id=?",(sid,)).fetchone()
    if existing:return json.loads(existing[0])
    if c.execute("SELECT 1 FROM ce_receipt LIMIT 1").fetchone():raise ValueError("VERSION_REVIEW")
    selected=[];seen=set();counts=Counter();errors=Counter();n=0
    with path.open(encoding="utf-8-sig",newline="") as f:
        rd=csv.DictReader(f);fields=rd.fieldnames or []
        required={"Programme","Sub-programme","Action","Call year","Start date","End date","Project Number","Project Title","Project Summary","Project Status",MONEY,"Results Platform Project Card","Participating countries","Coordinator's name","Coordinator's country","Coordinator organisation type"}
        if not required<=set(fields) or len(set(fields))!=len(fields):raise ValueError("HEADER")
        slots=[int(m.group(1)) for k in fields if (m:=re.fullmatch(r"Partner (\d+) name",k))]
        if not slots or slots!=list(range(1,max(slots)+1)) or max(slots)>200:raise ValueError("PARTNER_COLUMNS")
        for i,r in enumerate(rd,1):
            n=i
            extra=r.pop(None,[])
            if extra:
                if len(extra)!=1 or not re.fullmatch(r"And [0-9]+ more partners",extra[0]):raise ValueError("CSV_WIDTH")
                counts["truncated_partner_rows"]+=1
            if any(v is None for v in r.values()):raise ValueError("CSV_WIDTH")
            pid=r["Project Number"].strip()
            if pid in seen:raise ValueError("DUPLICATE_PROJECT")
            seen.add(pid)
            try:v=project(r,max(slots))
            except (ValueError,TypeError) as e:
                errors[str(e)]+=1;continue
            if v:
                selected.append((i,*v));counts[v[0][-3]]+=1
    with c:
        sid,new=begin_snapshot(c,"creative_europe_20261217",sha,n)
        if not new:raise ValueError("INCOMPLETE_RECEIPT")
        for i,p,parties in selected:
            c.execute("INSERT INTO ce_project VALUES("+",".join("?" for _ in range(14))+")",(sid,p[0],i,*p[1:]))
            for party in parties:c.execute("INSERT INTO ce_participant VALUES(?,?,?,?,?,?)",(sid,p[0],*party))
        music=[p for _,p,_ in selected if p[-3]!="bg_only"];bg=[p for _,p,_ in selected if p[-2]]
        stats={"source_rows":n,"partner_columns":max(slots),"selected":len(selected),"music_matches":len(music),"bg_projects":len(bg),"bg_music_matches":sum(p[-2] for p in music),"match_basis":dict(counts),"excluded_errors":dict(errors),"participant_rows":sum(len(x[2]) for x in selected),"music_indicative_project_awards_eur":str(sum((Decimal(p[8]) for p in music if p[8] is not None),Decimal(0))),"qualified_opportunities":0,"sha256":sha}
        c.execute("INSERT INTO ce_receipt VALUES(?,?)",(sid,json.dumps(stats,sort_keys=True)))
    return stats
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True);p.add_argument("--csv",type=Path,required=True);a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_E);print(json.dumps(ingest(c,a.csv),indent=2))
