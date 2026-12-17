"""Bounded public music grant archives and conservative project-specific screening."""
import argparse,hashlib,json,re
from html.parser import HTMLParser
from decimal import Decimal
from datetime import date
from pathlib import Path
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot
from international import fetch

EVS="https://evs-musikstiftung.ch/en/project-funding/funding-projects/"
AMP="https://amphionfoundation.org/past-grants/50154"
SOURCES={"evs":EVS,"amphion":AMP}
SCHEMA_M="""
CREATE TABLE IF NOT EXISTS music_support_observation(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), row_number INTEGER NOT NULL,
 funder TEXT NOT NULL, recipient TEXT NOT NULL, location_raw TEXT,
 project_title TEXT, support_kind TEXT NOT NULL, reported_award_usd TEXT,
 source_url TEXT NOT NULL, PRIMARY KEY(snapshot_id,row_number));
CREATE TABLE IF NOT EXISTS music_archive_receipt(
 snapshot_id TEXT PRIMARY KEY REFERENCES snapshot(id), stats_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS funding_route_review(
 route_id TEXT NOT NULL, checked_on TEXT NOT NULL, expires_on TEXT NOT NULL,
 programme TEXT NOT NULL, call_state TEXT NOT NULL CHECK(call_state IN ('announced','watch','closed')),
 deadline TEXT, scope TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('conditional','ineligible','unknown')),
 missing_conditions TEXT NOT NULL, source_url TEXT NOT NULL,
 PRIMARY KEY(route_id,checked_on), CHECK(expires_on>=checked_on));
"""
def norm(s):return " ".join(s.split())
class Archive(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.cards=[];self.card=None;self.field=None;self.buf=[];self.rows=[];self.row=None;self.cell=None;self.table=False;self.tables=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a" and "funding-project" in a.get("class","").split() and "c-archive-item" in a.get("class","").split():
            if self.card is not None:raise ValueError("NESTED_CARD")
            self.card={"url":a.get("href")};return
        if self.card is not None:
            for field,css in (("kind","c-archive-item_date"),("title","c-archive-item_title"),("recipient","c-archive-item_project")):
                if css in a.get("class","").split():
                    if self.field is not None:raise ValueError("NESTED_FIELD")
                    self.field=(field,tag);self.buf=[];break
        if tag=="table":self.table=True;self.tables+=1
        if self.table and tag=="tr":self.row=[]
        if self.row is not None and tag in ("td","th"):self.cell=tag;self.buf=[]
    def handle_data(self,data):
        if self.field is not None or self.cell is not None:self.buf.append(data)
    def handle_endtag(self,tag):
        if self.field is not None and self.field[1]==tag:
            self.card[self.field[0]]=norm("".join(self.buf));self.field=None;self.buf=[]
        if tag=="a" and self.card is not None:
            self.cards.append(self.card);self.card=None
        if self.cell==tag:
            self.row.append(norm("".join(self.buf)));self.cell=None;self.buf=[]
        if tag=="tr" and self.row is not None:self.rows.append(self.row);self.row=None
        if tag=="table":self.table=False
def parse(data,key):
    p=Archive();p.feed(data.decode("utf-8"));p.close()
    out=[]
    if key=="evs":
        seen=set()
        for r in p.cards:
            if set(r)!={"url","kind","title","recipient"} or not all(r.values()):raise ValueError("EVS_CARD")
            if not re.fullmatch(r"https://evs-musikstiftung\.ch/en/funding-project/[A-Za-z0-9_-]+/",r["url"]) or r["url"] in seen:raise ValueError("EVS_URL")
            seen.add(r["url"])
            out.append(("Ernst von Siemens Music Foundation",r["recipient"],None,r["title"],r["kind"],None,r["url"]))
        if not 1<=len(out)<=300:raise ValueError("EVS_COUNT")
    elif key=="amphion":
        if p.tables!=1 or not p.rows or p.rows[0]!=["Organization","Location","Project Description","Award"]:raise ValueError("AMP_HEADER")
        for r in p.rows[1:]:
            if len(r)!=4 or not r[0] or not re.fullmatch(r"\$[0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?",r[3]):raise ValueError("AMP_ROW")
            out.append(("Amphion Foundation",r[0],r[1] or None,None,"2026_spring_award",r[3][1:].replace(",",""),AMP))
        if len(out)!=106:raise ValueError("AMP_COUNT")
    else:raise ValueError("SOURCE")
    return out
def ingest(c,key,data):
    rows=parse(data,key);sha=hashlib.sha256(data).hexdigest()
    stats={"source":key,"rows":len(rows),"known_awards":sum(r[5] is not None for r in rows),"reported_award_usd":str(sum((Decimal(r[5]) for r in rows if r[5] is not None),Decimal(0))) if key=="amphion" else None,"sha256":sha}
    with c:
        sid,new=begin_snapshot(c,"music_archive_"+key,sha,len(rows))
        if new:
            if c.execute("SELECT 1 FROM music_archive_receipt r JOIN snapshot s ON s.id=r.snapshot_id WHERE s.source=?",("music_archive_"+key,)).fetchone():raise ValueError("VERSION_REVIEW")
            c.executemany("INSERT INTO music_support_observation VALUES(?,?,?,?,?,?,?,?,?)",[(sid,i,*r) for i,r in enumerate(rows,1)])
            c.execute("INSERT INTO music_archive_receipt VALUES(?,?)",(sid,json.dumps(stats,sort_keys=True)))
        else:
            assert json.loads(c.execute("SELECT stats_json FROM music_archive_receipt WHERE snapshot_id=?",(sid,)).fetchone()[0])==stats
    return stats
ROUTES=[
("evs_2027","Ernst von Siemens Project Funding","announced","2027-03-01T14:00:00+01:00","new_music_project","conditional","Contemporary music programme; budget and cofunding; applicant and project timing confirmed.","https://evs-musikstiftung.ch/en/project-funding/"),
("amphion_2027","Amphion Spring","watch",None,"professional_performance","conditional","2027 final rules/deadline; exclusively contemporary American composers for non-US applicants under 2026 rules; foreign nonprofit equivalence, professional history, repertoire and budget.","https://amphionfoundation.org/programs/amphion-grant-program"),
("ce_coop_2027","Creative Europe Cooperation 2027","watch",None,"eu_cooperation","conditional","Call text pending; consortium, project design, legal eligibility, cofinancing and budget.","https://culture.ec.europa.eu/it/whats-new/news/creative-europe-in-2027-one-last-year-before-the-new-budget-cycle"),
("kurt_weill_2027","Kurt Weill Foundation Professional Performance","watch",None,"weill_blitzstein_performance","conditional","Specific Weill or Blitzstein repertoire, nonprofit status, project budget and licensing; annual additional June 1 intake accepts all categories; confirm 2027 timing.","https://www.kwf.org/grants-program-collaborative-initiatives/professional-performance/"),
("eit_resilience_2027","EIT Culture & Creativity Resilience Roadmaps","announced","2027-01-25T17:00:00+01:00","community_resilience","conditional","Full call eligibility and partnership rules; real community resilience project, not general concert funding.","https://eit-culture-creativity.eu/your-opportunities/calls-funding/resilience-roadmaps")
]
def seed_routes(c):
    with c:
        for i,name,state,deadline,scope,decision,missing,url in ROUTES:
            c.execute("INSERT OR IGNORE INTO funding_route_review VALUES(?,?,?,?,?,?,?,?,?,?)",(i,"2026-12-18","2027-01-01",name,state,deadline,scope,decision,missing,url))
def report(c,asof):
    date.fromisoformat(asof)
    rows=[dict(r) for r in c.execute("SELECT * FROM funding_route_review WHERE checked_on<=? ORDER BY route_id,checked_on DESC",(asof,))]
    seen=set();routes=[]
    for r in rows:
        if r["route_id"] in seen:continue
        seen.add(r["route_id"])
        if r["expires_on"]<asof:r["decision"]="unknown"
        if r["deadline"] and r["deadline"][:10]<asof:r["call_state"]="closed"
        r["qualified"]=False;routes.append(r)
    return {"archives":[json.loads(r[0]) for r in c.execute("SELECT stats_json FROM music_archive_receipt ORDER BY snapshot_id")],"routes":routes,"qualified_opportunities":0}
def run(c,rawdir):
    for k,u in SOURCES.items():
        data=fetch(u);sha=hashlib.sha256(data).hexdigest();p=rawdir/("music_archive_"+k+"-"+sha+".html")
        if not p.exists():p.write_bytes(data)
        if p.read_bytes()!=data:raise ValueError("RAW_HASH")
        print(json.dumps(ingest(c,k,data)),flush=True)
    seed_routes(c)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",type=Path,required=True);p.add_argument("--fetch",action="store_true");p.add_argument("--as-of",required=True);a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_M)
        if a.fetch:run(c,a.db.parent/"raw")
        print(json.dumps(report(c,a.as_of),indent=2))
