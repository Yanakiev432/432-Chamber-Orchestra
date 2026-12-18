"""Local OS-owner review journal. No API dispatch, no CRM mutation, no send authority."""
import argparse,hashlib,json,sqlite3,secrets
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone,timedelta,date
from applicant_dossier import canonical,digest,packets,freeze,ROOT
from registry import connect
SCHEMA_R="""
CREATE TABLE IF NOT EXISTS owner_review_event(
 event_id TEXT PRIMARY KEY, route_id TEXT NOT NULL, packet_sha256 TEXT NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('reviewed','rejected','withdrawn')),
 reviewed_at TEXT NOT NULL, expires_at TEXT NOT NULL, previous_hash TEXT,
 event_sha256 TEXT NOT NULL UNIQUE, note TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS owner_review_no_update BEFORE UPDATE ON owner_review_event BEGIN SELECT RAISE(ABORT,'APPEND_ONLY');END;
CREATE TRIGGER IF NOT EXISTS owner_review_no_delete BEFORE DELETE ON owner_review_event BEGIN SELECT RAISE(ABORT,'APPEND_ONLY');END;
"""
def utc(t):
    if not isinstance(t,datetime) or t.tzinfo is None:raise ValueError("UTC")
    return t.astimezone(timezone.utc)
def rows(c):
    return c.execute("SELECT event_id,route_id,packet_sha256,decision,reviewed_at,expires_at,previous_hash,event_sha256,note FROM owner_review_event ORDER BY rowid").fetchall()
def event_payload(r):
    return dict(zip(("event_id","route_id","packet_sha256","decision","reviewed_at","expires_at","previous_hash","note"),(*r[:7],r[8])))
def verify(c):
    last=None
    for r in rows(c):
        if r[6]!=last or digest(event_payload(r))!=r[7]:raise ValueError("REVIEW_CHAIN")
        last=r[7]
    return last
def append(c,p,decision,note,now,confirm):
    now=utc(now)
    if decision not in ("reviewed","rejected","withdrawn"):raise ValueError("DECISION")
    if type(note) is not str or not 1<=len(note.strip())<=1000:raise ValueError("NOTE")
    if set(p)!={"packet","sha256"} or digest(p["packet"])!=p["sha256"]:raise ValueError("PACKET_HASH")
    packet=p["packet"];sha=p["sha256"]
    if confirm!=decision.upper()+" "+sha:raise ValueError("CONFIRM_EXACT_PACKET")
    if decision=="reviewed" and (packet["route_status"]!="announced" or packet["route_decision"]!="conditional" or not date.fromisoformat(packet["route_checked_on"])<=now.date()<=date.fromisoformat(packet["route_expires_on"])):raise ValueError("ROUTE_NOT_CURRENT")
    c.execute("BEGIN IMMEDIATE")
    try:
        prev=verify(c)
        d={"event_id":secrets.token_hex(16),"route_id":packet["route"],"packet_sha256":sha,"decision":decision,"reviewed_at":now.isoformat(),"expires_at":(now+timedelta(days=1)).isoformat(),"previous_hash":prev,"note":note.strip()}
        eh=digest(d);c.execute("INSERT INTO owner_review_event VALUES(?,?,?,?,?,?,?,?,?)",(d["event_id"],d["route_id"],sha,decision,d["reviewed_at"],d["expires_at"],prev,eh,d["note"]));c.commit()
    except Exception:c.rollback();raise
    return eh
def status(c,p,now):
    now=utc(now);verify(c)
    if digest(p["packet"])!=p["sha256"]:raise ValueError("PACKET_HASH")
    r=c.execute("SELECT packet_sha256,decision,reviewed_at,expires_at FROM owner_review_event WHERE route_id=? ORDER BY rowid DESC LIMIT 1",(p["packet"]["route"],)).fetchone()
    state="pending"
    if r:
        if r[0]!=p["sha256"]:state="changed"
        elif not datetime.fromisoformat(r[2])<=now<datetime.fromisoformat(r[3]):state="expired"
        else:state=r[1]
    if state=="reviewed" and not date.fromisoformat(p["packet"]["route_checked_on"])<=now.date()<=date.fromisoformat(p["packet"]["route_expires_on"]):state="expired"
    return {"review_state":state,"review_scope":"local_owner_content_review_only","send_authorized":False,"spend_authorized":False,"submission_authorized":False,"crm_write_authorized":False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("op",choices=["status","record"]);p.add_argument("--route");p.add_argument("--decision",choices=["reviewed","rejected","withdrawn"]);a=p.parse_args()
    # Local interactive OS session is the trust boundary, never exposed as a BRAIN capability.
    state=ROOT/"state";now=datetime.now(timezone.utc)
    d=freeze(state/"raw")
    with closing(sqlite3.connect((state/"gfi.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;ps=packets(c,now.date().isoformat(),d)
    with closing(connect(state/"owner-review.sqlite3")) as c:
        c.executescript(SCHEMA_R)
        if a.op=="status":
            print(json.dumps({x["packet"]["route"]:status(c,x,now) for x in ps},indent=2));return
        import sys
        if not sys.stdin.isatty() or not sys.stdout.isatty():raise SystemExit("INTERACTIVE_OWNER_TERMINAL_REQUIRED")
        sel=[x for x in ps if x["packet"]["route"]==a.route]
        if len(sel)!=1 or not a.decision:raise SystemExit("ROUTE_AND_DECISION_REQUIRED")
        x=sel[0];print(json.dumps(x,ensure_ascii=False,indent=2))
        print("Content review ONLY. Does not approve contact, legal eligibility, submission, spending, or CRM writes.")
        note=input("Review note: ");confirm=input("Type "+a.decision.upper()+" "+x["sha256"]+": ")
        finished=datetime.now(timezone.utc)
        if finished.date()!=now.date():raise SystemExit("REVIEW_DATE_CHANGED")
        print(append(c,x,a.decision,note,finished,confirm))
if __name__=="__main__":main()
