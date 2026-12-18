"""Fixed PostgreSQL read operations for GFI. No connection or SQL accepted from BRAIN input."""
import argparse,json,os,re,subprocess,sys
from datetime import date,timedelta
from pathlib import Path
from workbench import LANES,item
from domain import strict_json
ROOT=Path(__file__).resolve().parent
VIEWS=("research_snapshot","api_research_queue","api_programmes","api_route_history","api_donor_signals","api_us_crossborder","api_eu_partners","api_music_peers")
SCOPE="postgresql_read_only"
OPS=("snapshot","research_queue","programmes","candidate_research","funding_routes","proposal_summaries","daily_status")
def limit(v):
    if type(v) is not int or not 1<=v<=50:raise ValueError("LIMIT")
    return v
def iso(s):
    if not isinstance(s,str) or date.fromisoformat(s).isoformat()!=s:raise ValueError("AS_OF")
    return s
def rows(query,view,tail=""):
    if view not in VIEWS:raise ValueError("VIEW")
    q="SELECT coalesce(json_agg(row_to_json(q)),'[]'::json) FROM (SELECT * FROM gfi_432."+view+" "+tail+") q;"
    r=json.loads(query(q))
    if type(r) is not list:raise ValueError("RESULT")
    return r
def queue(query,n):
    return rows(query,"api_research_queue",'ORDER BY historical_rank,eik COLLATE "C" LIMIT '+str(limit(n)))
def candidates(query,lane,n):
    n=limit(n);suffix=" LIMIT "+str(n)
    if lane=="bg_corporate":
        return [item("BG:EIK:"+r["eik"],r["name"] or r["eik"],"BG","https://portal.registryagency.bg/","historical_rank:"+str(r["historical_rank"]),"Verify current legal status, financial period, giving history and official business contact.") for r in queue(query,n)]
    if lane=="bg_donor_signals":
        return [item("donor_signal:"+r["id"],r["organization"],r["country"],r["url"],r["kind"],"Resolve legal entity and verify current arts sponsorship or partnership criteria.") for r in rows(query,"api_donor_signals","ORDER BY CASE kind WHEN 'culture_adjacent' THEN 0 ELSE 1 END,published DESC,id COLLATE \"C\""+suffix)]
    if lane=="us_crossborder":
        return [item(r["snapshot_id"]+":"+str(r["row_number"]),r["funder_name"],"US",r["source_url"],"reported_non_US_country_code:"+r["recipient_country_raw"]+"; matched_rows:"+str(r["n"]),"Confirm original filing and country code, recipient identity, current international programme and application policy.") for r in rows(query,"api_us_crossborder",'ORDER BY n DESC,funder_ein COLLATE "C"'+suffix)]
    if lane=="eu_partners":
        return [item(r["snapshot_id"]+":"+r["project_id"]+":"+str(r["slot"]),r["name"],r["country"],r["source_url"],"historical_cooperation:"+r["title"],"Check current legal identity, artistic fit, consortium interest and 2027 cooperation eligibility.") for r in rows(query,"api_eu_partners","ORDER BY CASE match_basis WHEN 'title' THEN 0 ELSE 1 END,call_year DESC NULLS LAST,project_id COLLATE \"C\",slot"+suffix)]
    if lane=="music_peers":
        return [item("360giving:"+r["org_id"],r["name"],"GB",r["source_url"],r["peer_kind"],"Study repertoire, grant history and collaboration fit; not a donor.") for r in rows(query,"api_music_peers","ORDER BY CASE peer_kind WHEN 'chamber' THEN 0 WHEN 'historical_performance' THEN 1 ELSE 2 END,org_id COLLATE \"C\""+suffix)]
    raise ValueError("LANE")
def routes(query,asof):
    iso(asof)
    # Bounded by source review dates; do not silently use today's state for historical queries.
    data=rows(query,"api_route_history","WHERE checked_on<='"+asof+"' ORDER BY route_id COLLATE \"C\",checked_on DESC LIMIT 10001")
    if len(data)>10000:raise ValueError("ROUTE_LIMIT")
    seen=set();out=[]
    for r in data:
        if r["route_id"] in seen:continue
        seen.add(r["route_id"])
        if r["expires_on"]<asof:r["decision"]="unknown"
        if r["deadline"] and r["deadline"][:10]<asof:r["call_state"]="closed"
        r["qualified"]=False;out.append(r)
    return out
def proposals(rr):
    m={r["route_id"]:r for r in rr};out=[]
    for d in json.loads((ROOT/"proposal_concepts.json").read_text(encoding="utf-8")):
        r=m.get(d["route"])
        if r:out.append({"route":d["route"],"title":d["title"],"programme":r["programme"],"route_status":r["call_state"],"eligibility":r["decision"],"source_url":r["source_url"],"deadline":r["deadline"],"ready_for_manual_handoff":False})
    return out
def dispatch(query,op,args):
    if type(args) is not dict or op not in OPS:raise ValueError("ARGS")
    expected=set() if op=="snapshot" else {"limit"} if op in ("research_queue","programmes") else {"lane","limit"} if op=="candidate_research" else {"as_of"}
    if set(args)!=expected:raise ValueError("ARGS")
    if op=="snapshot":
        r=rows(query,"research_snapshot")
        if len(r)!=1:raise ValueError("SNAPSHOT")
        return r[0]|{"scope":SCOPE}
    if op=="research_queue":out=queue(query,args["limit"])
    elif op=="programmes":out=rows(query,"api_programmes","ORDER BY CASE status WHEN 'announced' THEN 0 WHEN 'watch' THEN 1 ELSE 2 END,deadline NULLS FIRST,id COLLATE \"C\" LIMIT "+str(limit(args["limit"])))
    elif op=="candidate_research":out=candidates(query,args["lane"],args["limit"])
    else:
        asof=iso(args["as_of"]);rr=routes(query,asof)
        if op=="funding_routes":out=rr[:50]
        elif op=="proposal_summaries":out=proposals(rr)[:50]
        else:
            d=date.fromisoformat(asof)
            return {"as_of":asof,"scope":SCOPE,"route_count":len(rr),"route_statuses":{s:sum(r["call_state"]==s for r in rr) for s in ("announced","watch","closed")},
             "stale_route_reviews":[r["route_id"] for r in rr if r["expires_on"]<asof],
             "deadlines_within_45_days":[r["route_id"] for r in rr if r["call_state"]!="closed" and r["deadline"] and d<=date.fromisoformat(r["deadline"][:10])<=d+timedelta(days=45)],
             "draft_count":len(proposals(rr)),"research_tasks":{l:len(candidates(query,l,50)) for l in LANES},
             "qualified_opportunities":dispatch(query,"snapshot",{})["qualified_opportunities"],"system_extra_cost_eur":"0.00","paid_api_used":False,"external_writes":0,"send_authorized":False}
    return {"items":out,"scope":SCOPE}
def local_query(sql):
    # For operator-approved production installation only. No fallback to a different role or database.
    service=os.environ.get("GFI_PG_SERVICE")
    if service!="gfi432_reader":raise ValueError("READER_SERVICE_REQUIRED")
    env=os.environ.copy()
    for k in tuple(env):
        if k.startswith("PG") and k not in ("PGSERVICEFILE","PGPASSFILE"):env.pop(k)
    env.update(PGSERVICE=service,PGCLIENTENCODING="UTF8",PGCONNECT_TIMEOUT="4",PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=5000 -c search_path=pg_catalog")
    prefix="SELECT current_user='gfi432_reader' AND current_database()='gfi432' AND current_setting('server_version_num')::int BETWEEN 180000 AND 189999 AND current_setting('transaction_read_only')='on' AND NOT (SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR rolreplication FROM pg_roles WHERE rolname=current_user) AND (inet_server_addr() IS NULL OR inet_server_addr() <<= inet '127.0.0.0/8' OR inet_server_addr()=inet '::1') AND NOT EXISTS(SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=current_user)) AS gfi_ok"
    script=prefix+" \\gset\n\\if :gfi_ok\n\\echo GFI_READER_OK\n"+sql+"\n\\else\n\\echo DENIED\n\\endif\n"
    p=subprocess.run(["psql","-X","-w","-qAt","-v","ON_ERROR_STOP=1"],input=script.encode(),capture_output=True,env=env,timeout=12)
    if p.returncode:raise ValueError("PG_READ_FAILED")
    a,sep,b=p.stdout.decode("utf-8").partition("\n")
    if a.strip()!="GFI_READER_OK" or not sep:raise ValueError("READER_IDENTITY")
    return b.strip()
def main():
    p=argparse.ArgumentParser();p.add_argument("op",choices=OPS);a=p.parse_args()
    if os.environ.get("GFI_PG_ACTIVATED")!="1":raise SystemExit("NOT_ACTIVATED")
    raw=sys.stdin.buffer.read(65537)
    if len(raw)>65536:raise SystemExit("INPUT_TOO_LARGE")
    print(json.dumps(dispatch(local_query,a.op,strict_json(raw)),ensure_ascii=True,allow_nan=False))
if __name__=="__main__":main()
