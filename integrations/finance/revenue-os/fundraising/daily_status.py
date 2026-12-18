"""Deterministic private status; no scheduled task, no network, no paid API."""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing
from datetime import date,datetime,timedelta,timezone
from workbench import LANES,candidates,routes,DB
from proposal_desk import concepts
def status(c,asof):
    d=date.fromisoformat(asof)
    if d.isoformat()!=asof:raise ValueError("AS_OF")
    route_rows=routes(c,asof)
    stale=[r["route_id"] for r in route_rows if r["expires_on"]<asof]
    due=[r["route_id"] for r in route_rows if r["call_state"]!="closed" and r["deadline"] and d<=date.fromisoformat(r["deadline"][:10])<=d+timedelta(days=45)]
    return {"as_of":asof,"scope":"private_staging","route_count":len(route_rows),
      "route_statuses":{s:sum(r["call_state"]==s for r in route_rows) for s in ("announced","watch","closed")},
      "stale_route_reviews":stale,"deadlines_within_45_days":due,"draft_count":len(concepts(c,asof)),
      "research_tasks":{l:len(candidates(c,l,50)) for l in LANES},
      "qualified_opportunities":c.execute("SELECT count(*) FROM opportunity WHERE status='qualified'").fetchone()[0],
      "system_extra_cost_eur":"0.00","paid_api_used":False,"external_writes":0,"send_authorized":False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--as-of",required=True);a=p.parse_args()
    with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");r=status(c,a.as_of)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
