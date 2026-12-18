"""Draft BRAIN read-only exchange contract. No registration or live dispatch."""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing
from qualification import queue
from registry import summary
from workbench import candidates,routes,LANES
from daily_status import status as daily_status
from proposal_desk import concepts
ROOT=Path(__file__).resolve().parent
DEFAULT=ROOT/'state/gfi.sqlite3'
def obj(props):return {"type":"object","properties":props,"required":list(props),"additionalProperties":False}
def num(lo=0,hi=None):
    r={"type":"integer","minimum":lo}
    if hi is not None:r["maximum"]=hi
    return r
def string():return {"type":"string"}
def nullable_string():return {"type":["string","null"]}
def catalog():
    specs=[
      ("snapshot",obj({}),obj({"identifiers":num(),"bg_observations":num(),"international_observations":num(),"donor_signals":num(),"programme_records":num(),"verified_eligibility":num(),"qualified_opportunities":num(),"scope":string()})),
      ("research_queue",obj({"limit":num(1,50)}),obj({"items":{"type":"array","maxItems":50,"items":obj({"eik":string(),"historical_rank":{"type":["integer","null"]},"name":nullable_string(),"action":string()})},"scope":string()})),
      ("programmes",obj({"limit":num(1,50)}),obj({"items":{"type":"array","maxItems":50,"items":obj({"id":string(),"organization":string(),"scope":string(),"kind":string(),"url":string(),"observed":string(),"deadline":nullable_string(),"status":string(),"eligibility":string(),"condition":string()})},"scope":string()}))]
    candidate=obj({k:string() for k in ('reference','name','country','source_url','basis','next_action')}|{'qualified':{'type':'boolean'}})
    route=obj({k:string() for k in ('route_id','programme','checked_on','expires_on','scope','call_state','decision','missing_conditions','source_url')}|{'deadline':nullable_string(),'qualified':{'type':'boolean'}})
    specs.extend([('candidate_research',obj({'lane':{'type':'string','enum':list(LANES)},'limit':num(1,50)}),obj({'items':{'type':'array','maxItems':50,'items':candidate},'scope':string()})),('funding_routes',obj({'as_of':string()}),obj({'items':{'type':'array','maxItems':50,'items':route},'scope':string()}))])
    day=obj({'as_of':string()})
    summary_schema=obj({'route':string(),'title':string(),'programme':string(),'route_status':string(),'eligibility':string(),'source_url':string(),'deadline':nullable_string(),'ready_for_manual_handoff':{'type':'boolean'}})
    specs.extend([('proposal_summaries',day,obj({'items':{'type':'array','maxItems':50,'items':summary_schema},'scope':string()})),('daily_status',day,obj({'as_of':string(),'scope':string(),'route_count':num(),'route_statuses':obj({k:num() for k in ('announced','watch','closed')}),'stale_route_reviews':{'type':'array','items':string()},'deadlines_within_45_days':{'type':'array','items':string()},'draft_count':num(),'research_tasks':obj({k:num() for k in LANES}),'qualified_opportunities':num(),'system_extra_cost_eur':string(),'paid_api_used':{'type':'boolean'},'external_writes':num(),'send_authorized':{'type':'boolean'}}))])
    tools=[];skills=[];resources=[]
    for op,inp,out in specs:
        t="revenue432.fundraising."+op;s="revenue432.skill.fundraising."+op;v="0.1.0";owner="432-revenue-os"
        description="Read-only staged fundraising "+op+"; not approval for outreach."
        tools.append(dict(id=t,version=v,description=description,input_schema=inp,output_schema=out,effects=["read"],reversible=True,approval_required=True,resource_scopes=["revenue432:fundraising:staging:read"],owner=owner,status="draft"))
        skills.append(dict(id=s,version=v,description=description,input_schema=inp,output_schema=out,required_tools=[t],required_permissions=["read"],runtime="python",entrypoint="disabled:"+t,owner=owner,status="draft",source_commit=None,content_hash=None))
        for k,i in (("tool",t),("skill",s)):
            resources.append(dict(capability_type=k,capability_id=i,capability_version=v,cpu_class="light",gpu_required=False,min_vram_mb=0,min_ram_mb=32,network_required=False,exclusive_resources=[],source_commit=None))
    return dict(format="432-brain-candidate-bundle/1",project_id="revenue432",registration_authorized=False,execution_authorized=False,tools=tools,skills=skills,resources=resources)
def strict_json(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("DUPLICATE_KEY")
            d[k]=v
        return d
    def bad(s):raise ValueError("NONFINITE")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def local_qa(op,args,db=DEFAULT):
    if type(args) is not dict:raise ValueError("ARGS")
    if op=="snapshot":
        if args:raise ValueError("ARGS")
    elif op in ("research_queue","programmes"):
        if set(args)!={"limit"} or type(args["limit"]) is not int or not 1<=args["limit"]<=50:raise ValueError("ARGS")
    elif op=="candidate_research":
        if set(args)!={"lane","limit"} or args["lane"] not in LANES or type(args["limit"]) is not int or not 1<=args["limit"]<=50:raise ValueError("ARGS")
    elif op in ("funding_routes","proposal_summaries","daily_status"):
        if set(args)!={"as_of"} or not isinstance(args["as_of"],str):raise ValueError("ARGS")
    else:raise ValueError("OPERATION")
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON")
        scope="staging_research_only"
        if op=="snapshot":
            return {"identifiers":c.execute("SELECT count(*) FROM entity").fetchone()[0],
            "bg_observations":c.execute("SELECT count(*) FROM observation").fetchone()[0],
            "international_observations":c.execute("SELECT count(*) FROM international_detail").fetchone()[0],
            "donor_signals":c.execute("SELECT count(*) FROM donor_signal").fetchone()[0],
            "programme_records":c.execute("SELECT count(*) FROM programme").fetchone()[0],
            "verified_eligibility":c.execute("SELECT count(*) FROM programme WHERE eligibility='verified'").fetchone()[0],
            "qualified_opportunities":c.execute("SELECT count(*) FROM opportunity WHERE status='qualified'").fetchone()[0],"scope":scope}
        if op=="candidate_research":return {"items":candidates(c,args["lane"],args["limit"]),"scope":scope}
        if op=="proposal_summaries":
            keys=("route","title","programme","route_status","eligibility","source_url","deadline","ready_for_manual_handoff")
            return {"items":[{k:d[k] for k in keys} for d in concepts(c,args["as_of"])[:50]],"scope":scope}
        if op=="daily_status":return daily_status(c,args["as_of"])
        if op=="funding_routes":return {"items":routes(c,args["as_of"])[:50],"scope":scope}
        if op=="research_queue":return {"items":queue(c,args["limit"]),"scope":scope}
        return {"items":[dict(r) for r in c.execute("SELECT * FROM programme ORDER BY CASE status WHEN 'announced' THEN 0 WHEN 'watch' THEN 1 ELSE 2 END,deadline,id LIMIT ?",(args["limit"],))],"scope":scope}
def main():
    import sys
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("op",choices=["catalog","snapshot","research_queue","programmes","candidate_research","funding_routes","proposal_summaries","daily_status"]);p.add_argument("--local-qa",action="store_true");a=p.parse_args()
    if a.op=="catalog":print(json.dumps(catalog(),indent=2));return
    if not a.local_qa:raise SystemExit("NOT_ACTIVATED")
    raw=sys.stdin.buffer.read(65537)
    if len(raw)>65536:raise SystemExit("INPUT_TOO_LARGE")
    print(json.dumps(local_qa(a.op,strict_json(raw)),ensure_ascii=True,allow_nan=False))
if __name__=="__main__":main()
