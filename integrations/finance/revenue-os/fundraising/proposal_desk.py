"""Source-bound, no-send proposal desk. Existing CRM remains the system of record."""
import argparse,hashlib,json,re,sqlite3
from pathlib import Path
from datetime import date
from contextlib import closing
from html.parser import HTMLParser
from registry import connect,SCHEMA,begin_snapshot,bg_eik
from international import fetch
from music_foundations import SCHEMA_M,report
ROOT=Path(__file__).resolve().parent
SCHEMA_P="""
CREATE TABLE IF NOT EXISTS proposal_source_review(
 snapshot_id TEXT PRIMARY KEY REFERENCES snapshot(id), source_key TEXT NOT NULL, url TEXT NOT NULL,
 checked_on TEXT NOT NULL, claim TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS proposal_route_basis(
 route_id TEXT NOT NULL, checked_on TEXT NOT NULL, snapshot_id TEXT NOT NULL REFERENCES proposal_source_review(snapshot_id),
 PRIMARY KEY(route_id,checked_on,snapshot_id),FOREIGN KEY(route_id,checked_on) REFERENCES funding_route_review(route_id,checked_on));
"""
class Visible(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ("script","style") and self.hidden:self.hidden-=1
    def handle_data(self,s):
        if not self.hidden:self.parts.append(s)
def norm(s):return " ".join(s.split()).casefold()
def checked(data,s):
    p=Visible();p.feed(data.decode("utf-8-sig"));p.close();t=norm(" ".join(p.parts))
    if not all(norm(x) in t for x in s["anchors"]):raise ValueError("SOURCE_MARKER_MISSING:"+s["key"])
    return hashlib.sha256(data).hexdigest()
def seed(c,rawdir,live=False,config=None):
    config=config or json.loads((ROOT/"proposal_routes.json").read_text(encoding="utf-8"))
    day=date.fromisoformat(config["checked_on"]);expiry=date.fromisoformat(config["expires_on"])
    if expiry<day:raise ValueError("REVIEW_DATES")
    # Fetch and verify all configured sources before changing the database.
    verified={}
    for s in config["sources"]:
        key=s["key"]
        if not re.fullmatch(r"[a-z0-9_]+",key):raise ValueError("SOURCE_KEY")
        if live:
            data=fetch(s["url"]);sha=checked(data,s);p=rawdir/("proposal_"+key+"-"+sha+".html")
            if not p.exists():p.write_bytes(data)
        else:
            fs=list(rawdir.glob("proposal_"+key+"-*.html"))
            if len(fs)!=1:raise ValueError("FROZEN_SOURCE:"+key)
            p=fs[0]
        data=p.read_bytes();sha=checked(data,s)
        if p.name!="proposal_"+key+"-"+sha+".html":raise ValueError("SOURCE_HASH")
        verified[key]=(s,sha)
    with c:
        refs={}
        for key,(s,sha) in verified.items():
            sid,_=begin_snapshot(c,"proposal_source_"+key,sha,1);refs[key]=sid
            c.execute("INSERT OR IGNORE INTO proposal_source_review VALUES(?,?,?,?,?)",(sid,key,s["url"],str(day),s["claim"]))
        for r in config["routes"]:
            sk=r["source_keys"];url=verified[sk[0]][0]["url"]
            row=(r["id"],str(day),str(expiry),r["name"],r["state"],r["deadline"],r["scope"],r["decision"],r["missing"],url)
            c.execute("INSERT OR IGNORE INTO funding_route_review VALUES(?,?,?,?,?,?,?,?,?,?)",row)
            if tuple(c.execute("SELECT * FROM funding_route_review WHERE route_id=? AND checked_on=?",row[:2]).fetchone())!=row:raise ValueError("ROUTE_REVISION_CONFLICT")
            for key in sk:c.execute("INSERT OR IGNORE INTO proposal_route_basis VALUES(?,?,?)",(r["id"],str(day),refs[key]))
            if r["subject"]:
                # Registry identifier reported by the organisation itself. Not a current legal-status verification.
                if r["subject"][:2]!=["BG","EIK"] or not bg_eik(r["subject"][2]):raise ValueError("EIK")
                c.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?)",r["subject"])
    return {"sources":len(verified),"routes":len(config["routes"])}
def concepts(c,asof):
    route_rows={r["route_id"]:r for r in report(c,asof)["routes"]}
    config=json.loads((ROOT/"proposal_concepts.json").read_text(encoding="utf-8"))
    out=[]
    for d in config:
        r=route_rows.get(d["route"])
        if not r:continue
        row=dict(d);row.update(route_status=r["call_state"],eligibility=r["decision"],source_url=r["source_url"],checked_on=r["checked_on"],expires_on=r["expires_on"],
            programme=r["programme"],deadline=r["deadline"],missing_conditions=r["missing_conditions"],
            project_budget_eur=None,requested_eur=None,confirmed_cofinancing_eur=None,
            system_additional_cost_eur=0,stage="draft_for_owner_review",qualification_authorized=False,
            contact_authorized=False,submission_authorized=False,
            ready_for_manual_handoff=False,crm_owner="Brevo",checks_required=["Applicant legal status and representative","Approved artistic concept and repertoire","Current eligibility and timing","Evidence-backed budget and co-financing","Rights, partner and venue confirmations as applicable","Owner review and separate consent/suppression check"])
        row["source_evidence"]=[dict(x) for x in c.execute("SELECT s.source_key,s.url,s.claim,s.snapshot_id FROM proposal_route_basis b JOIN proposal_source_review s USING(snapshot_id) WHERE b.route_id=? AND b.checked_on=? ORDER BY s.source_key",(r["route_id"],r["checked_on"]))]
        out.append(row)
    return out
def render(asof,drafts):
    s=["# 432 — проектни концепции за лично одобрение","Дата: "+asof,"Вътрешен документ. Не е одобрена оферта или кандидатура. Не изпращай автоматично. Бюджетите и партньорите не са потвърдени."]
    for d in drafts:
        s+=["## "+d["title"],"**"+d["programme"]+"** — "+d["route_status"]+" / "+d["eligibility"],"Източник: "+d["source_url"],"Срок: "+(d["deadline"] or "непотвърден/текущ прием"),d["premise"],"### Идея",d["idea"],"### Резултати",*["- "+v for v in d["deliverables"]],"### Условия",*["- "+v for v in d["conditions"]],d["missing_conditions"],"### Работен начален текст",d["opening"],"### Преди предаване",*["- [ ] "+v for v in d["checks_required"]],"Бюджет: предстои. Искана сума: предстои. Съфинансиране: непотвърдено.",""]
    return "\n\n".join(s)+"\n"
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True);p.add_argument("--as-of",required=True);p.add_argument("--ingest",choices=["live","frozen"]);p.add_argument("--drafts",action="store_true");a=p.parse_args()
    date.fromisoformat(a.as_of)
    if a.ingest:
        with closing(connect(a.db)) as c:
            c.executescript(SCHEMA+SCHEMA_M+SCHEMA_P)
            print(json.dumps(seed(c,a.db.parent/"raw",a.ingest=="live")))
    if a.drafts:
        with closing(sqlite3.connect(a.db.resolve().as_uri()+"?mode=ro",uri=True)) as c:
            c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");rows=concepts(c,a.as_of)
        data=json.dumps(rows,ensure_ascii=False,indent=2).encode("utf-8")
        digest=hashlib.sha256(data).hexdigest();target=a.db.parent/("proposal-desk-"+a.as_of+"-"+digest[:12])
        for ext,raw in ((".json",data),(".md",render(a.as_of,rows).encode("utf-8"))):
            f=Path(str(target)+ext)
            if f.exists() and f.read_bytes()!=raw:raise ValueError("DRAFT_COLLISION")
            if not f.exists():f.write_bytes(raw)
        print(json.dumps({"drafts":len(rows),"path":str(target),"send_authorized":False,"sha256":digest}))
if __name__=="__main__":main()
