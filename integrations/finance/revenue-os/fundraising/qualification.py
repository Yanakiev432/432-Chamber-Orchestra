"""Curated evidence and legacy-compatible fit rubric. No automated contact."""
import json,re,sqlite3
from pathlib import Path
from datetime import date
from urllib.parse import urlparse
from registry import connect,SCHEMA
from contextlib import closing
ROOT=Path(__file__).resolve().parent
SCHEMA_Q="""
CREATE TABLE IF NOT EXISTS donor_signal(
 id TEXT PRIMARY KEY, organization TEXT NOT NULL, country TEXT NOT NULL,
 kind TEXT NOT NULL, claim TEXT NOT NULL, url TEXT NOT NULL, published TEXT NOT NULL,
 observed TEXT NOT NULL, identity_state TEXT NOT NULL DEFAULT 'unresolved'
 CHECK(identity_state IN ('unresolved','reviewed')));
CREATE TABLE IF NOT EXISTS programme(
 id TEXT PRIMARY KEY, organization TEXT NOT NULL, scope TEXT NOT NULL,
 kind TEXT NOT NULL, url TEXT NOT NULL, observed TEXT NOT NULL, deadline TEXT,
 status TEXT NOT NULL CHECK(status IN ('announced','closed','watch')),
 eligibility TEXT NOT NULL CHECK(eligibility IN ('unknown','ineligible','verified')),
 condition TEXT NOT NULL);
"""
DIMENSIONS=("cultural_fit","decision_access","financial_capacity","reputational_safety","useful_beyond_money")
def validate_url(url):
    p=urlparse(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password:raise ValueError("SOURCE_URL")
def seed(c,seedpath=ROOT/'research_seed.json'):
    data=json.loads(Path(seedpath).read_text(encoding="utf-8"))
    with c:
        for r in data["signals"]:
            validate_url(r["url"]);date.fromisoformat(r["published"]);date.fromisoformat(r["observed"])
            c.execute("INSERT OR IGNORE INTO donor_signal(id,organization,country,kind,claim,url,published,observed) VALUES(?,?,?,?,?,?,?,?)",tuple(r[k] for k in ("id","organization","country","kind","claim","url","published","observed")))
        for r in data["calls"]:
            validate_url(r["url"]);date.fromisoformat(r["observed"])
            if r["deadline"]:date.fromisoformat(r["deadline"][:10])
            c.execute("INSERT OR IGNORE INTO programme VALUES(?,?,?,?,?,?,?,?,?,?)",tuple(r[k] for k in ("id","organization","scope","kind","url","observed","deadline","status","eligibility","condition")))
def assess_fit(dimensions,risk):
    # Brevo's established 5 x 1-5 model; new scores need reviewed source evidence.
    if type(dimensions) is not dict or set(dimensions)!=set(DIMENSIONS) or risk not in ("clear","unknown","blocked"):
        raise ValueError("FIT_SCHEMA")
    values=[]
    for k in DIMENSIONS:
        v=dimensions[k]
        if v is None:continue
        if type(v) is not dict or set(v)!={"score","evidence_id","reviewed"} or type(v["score"]) is not int or not 1<=v["score"]<=5 or not isinstance(v["evidence_id"],str) or not v["evidence_id"].strip() or v["reviewed"] is not True:
            raise ValueError("EVIDENCE_REQUIRED")
        values.append(v["score"])
    complete=len(values)==5
    score=sum(values) if complete else None
    if risk=="blocked": action="blocked"
    elif risk!="clear" or not complete: action="research"
    elif score>=20: action="priority_review"
    elif score>=15: action="qualify"
    elif score>=10: action="nurture"
    else: action="deprioritize"
    return {"score":score,"known_dimensions":len(values),"missing_dimensions":5-len(values),"risk":risk,"action":action,"send_authorized":False}
def queue(c,limit=20):
    if type(limit) is not int or not 1<=limit<=50:raise ValueError("LIMIT")
    # Read-only queue, no contacts or owner notes; not claimed or dispatched.
    q="""SELECT l.raw_identifier AS eik, min(l.rank) AS historical_rank,
      (SELECT name FROM observation o WHERE o.identifier=l.identifier AND o.state='candidate' ORDER BY o.source_updated DESC,o.row_number LIMIT 1) AS name,
      'refresh_financials_identity_and_fit' AS action
      FROM legacy_rank l WHERE list_kind='batch50' AND state='historical_matched'
      GROUP BY l.raw_identifier,l.identifier ORDER BY min(l.rank),l.raw_identifier LIMIT ?"""
    return [dict(r) for r in c.execute(q,(limit,))]
def report(c):
    return {"donor_signals":c.execute("SELECT count(*) FROM donor_signal").fetchone()[0],
        "programmes":dict(c.execute("SELECT status,count(*) FROM programme GROUP BY status")),
        "verified_eligibility":c.execute("SELECT count(*) FROM programme WHERE eligibility='verified'").fetchone()[0],
        "research_queue":queue(c,5)}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--db",type=Path,required=True);a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_Q);seed(c)
        print(json.dumps(report(c),ensure_ascii=True,indent=2))
