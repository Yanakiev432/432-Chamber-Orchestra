"""Read-only Brevo plan/list preflight. Never creates a contact, deal, or message."""
import argparse,json,os,urllib.request,urllib.error
from pathlib import Path
from international import NoRedirect
BASE="https://api.brevo.com/v3"
LISTS=("01 Listening Circle","02 Sponsor Prospects","03 Donors / Patrons","04 Time & Expertise","05 Hosts / Venues","06 Media","07 Do Not Contact")
ENDPOINTS=("/account","/contacts/lists?limit=50&offset=0","/crm/deals?limit=1&offset=0")
def load_key(path=None):
    k=os.environ.get("BREVO_API_KEY")
    if k:return k
    if path:
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
            if line.strip().startswith("BREVO_API_KEY="):
                v=line.strip().split("=",1)[1].strip()
                if len(v)>1 and v[0]==v[-1] and v[0] in ("'",'"'):v=v[1:-1]
                if v:return v
    raise ValueError("KEY_NOT_PROVISIONED")
def get(key,endpoint):
    if endpoint not in ENDPOINTS:raise ValueError("ENDPOINT")
    req=urllib.request.Request(BASE+endpoint,headers={"api-key":key,"Accept":"application/json","User-Agent":"432-GFI/0.8"},method="GET")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
            b=res.read(1000001)
            if len(b)>1000000:raise ValueError("RESPONSE_SIZE")
            return json.loads(b)
    except urllib.error.HTTPError as ex:raise ValueError("HTTP_"+str(ex.code)) from None
def summarize(account,lists,deals):
    # No account identity, tracker key, SMTP metadata, contacts or deal names leave memory.
    verticals=account.get("planVerticals",[])
    allowed={"marketing","crm","chat","sales"}
    plans=[]
    for p in verticals:
        category=str(p.get("planCategory","")).lower()
        if category in allowed:
            pt=str(p.get("planType","")).lower();st=str(p.get("status","")).lower()
            plans.append({"category":category,"type":pt if pt in {"free","starter","standard","professional","enterprise","paid"} else "unknown","status":st if st in {"active","inactive","expired","cancelled","trial"} else "unknown"})
    crm=[p for p in plans if p["category"] in {"crm","sales"} and p["status"]=="active"]
    free=bool(crm) and all(p["type"]=="free" for p in crm)
    rows=lists.get("lists",[])
    count=lists.get("count")
    complete=type(count) is int and count==len(rows)
    present={name:sum(r.get("name")==name for r in rows) for name in LISTS}
    deal_count=deals.get("count",deals.get("total"))
    return {"account_access":True,"plan_verticals":plans,"crm_free_verified":free,"list_inventory_complete":complete,"canonical_list_matches":present,"all_canonical_lists_unique":complete and all(n==1 for n in present.values()),"deal_count_reported":deal_count if type(deal_count) is int and deal_count>=0 else None,"deal_sample_reachable":isinstance(deals.get("items"),list),"open_deal_count_verified":False,"writes":0,"outreach_authorized":False,"upgrade_authorized":False}
def probe(key):
    return summarize(*(get(key,p) for p in ENDPOINTS))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--env-file",type=Path);a=p.parse_args()
    try:print(json.dumps(probe(load_key(a.env_file)),indent=2))
    except Exception as e:
        print(json.dumps({"status":"blocked","reason":str(e) if isinstance(e,ValueError) and str(e) in {"KEY_NOT_PROVISIONED","RESPONSE_SIZE",*[f"HTTP_{i}" for i in range(400,600)]} else type(e).__name__,"writes":0}))
        raise SystemExit(2)
if __name__=="__main__":main()
