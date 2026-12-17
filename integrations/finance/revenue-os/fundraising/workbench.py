"""Read-only owner research lanes. Evidence-linked tasks, not outreach or qualification."""
import argparse,json,sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from qualification import queue
from music_foundations import report
ROOT=Path(__file__).resolve().parent
DB=ROOT/"state/gfi.sqlite3"
LANES=("bg_corporate","bg_donor_signals","us_crossborder","eu_partners","music_peers")
def item(ref,name,country,url,basis,action):
    return dict(reference=ref,name=name,country=country,source_url=url,basis=basis,next_action=action,qualified=False)
def candidates(c,lane,limit):
    if lane not in LANES or type(limit) is not int or not 1<=limit<=50:raise ValueError("QUEUE_ARGS")
    if lane=="bg_corporate":
        return [item("BG:EIK:"+r["eik"],r["name"] or r["eik"],"BG","https://portal.registryagency.bg/","historical_rank:"+str(r["historical_rank"]),"Verify current legal status, financial period, giving history and official business contact.") for r in queue(c,limit)]
    if lane=="bg_donor_signals":
        return [item("donor_signal:"+r["id"],r["organization"],r["country"],r["url"],r["kind"],"Resolve legal entity and verify current arts sponsorship or partnership criteria.") for r in c.execute("SELECT * FROM donor_signal ORDER BY CASE kind WHEN 'culture_adjacent' THEN 0 ELSE 1 END,published DESC,id LIMIT ?",(limit,))]
    if lane=="us_crossborder":
        q="""WITH ranked AS (
        SELECT *,count(*) OVER(PARTITION BY funder_ein) AS n,
        row_number() OVER(PARTITION BY funder_ein ORDER BY period_end DESC,row_number) AS pos
        FROM nccs_paid_reviewable WHERE recipient_country_raw IS NOT NULL AND trim(recipient_country_raw)<>'' AND upper(trim(recipient_country_raw)) NOT IN ('US','USA'))
        SELECT * FROM ranked WHERE pos=1 ORDER BY n DESC,funder_ein LIMIT ?"""
        return [item(r["snapshot_id"]+":"+str(r["row_number"]),r["funder_name"],"US",r["source_url"],"reported_non_US_country_code:"+r["recipient_country_raw"]+"; matched_rows:"+str(r["n"]),"Confirm original filing and country code, recipient identity, current international programme and application policy.") for r in c.execute(q,(limit,))]
    if lane=="eu_partners":
        q="""SELECT p.snapshot_id,p.project_id,p.title,p.call_year,p.source_url,t.slot,t.name,t.country
        FROM ce_project p JOIN ce_participant t USING(snapshot_id,project_id)
        WHERE p.bg_participation=1 AND p.match_basis<>'bg_only' AND p.action='Cooperation projects'
        AND t.country IS NOT NULL AND t.name NOT LIKE 'CME %' AND t.name<>'Receiving International Partner'
        ORDER BY CASE p.match_basis WHEN 'title' THEN 0 ELSE 1 END,p.call_year DESC,p.project_id,t.slot LIMIT ?"""
        return [item(r["snapshot_id"]+":"+r["project_id"]+":"+str(r["slot"]),r["name"],r["country"],r["source_url"],"historical_cooperation:"+r["title"],"Check current legal identity, artistic fit, consortium interest and 2027 cooperation eligibility.") for r in c.execute(q,(limit,))]
    q="""SELECT org_id,name,peer_kind,source_url FROM funding_peer ORDER BY CASE peer_kind WHEN 'chamber' THEN 0 WHEN 'historical_performance' THEN 1 ELSE 2 END,org_id LIMIT ?"""
    return [item("360giving:"+r["org_id"],r["name"],"GB",r["source_url"],r["peer_kind"],"Study repertoire, grant history and collaboration fit; not a donor.") for r in c.execute(q,(limit,))]
def routes(c,asof):
    if not isinstance(asof,str) or date.fromisoformat(asof).isoformat()!=asof:raise ValueError("AS_OF")
    return report(c,asof)["routes"]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--as-of",required=True);p.add_argument("--limit",type=int,default=50);p.add_argument("--lane",choices=LANES);a=p.parse_args()
    with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON")
        result={"as_of":a.as_of,"scope":"staging_research_only","routes":routes(c,a.as_of),"lanes":{lane:candidates(c,lane,a.limit) for lane in ([a.lane] if a.lane else LANES)}}
        print(json.dumps(result,ensure_ascii=True,indent=2))
if __name__=="__main__":main()
