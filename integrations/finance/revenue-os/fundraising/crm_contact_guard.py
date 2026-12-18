"""Exact existing Brevo contact check, read-only, no recipient data persisted or returned."""
import argparse,json,re,urllib.request,urllib.error
from pathlib import Path
from brevo_preflight import get,load_key,BASE,LISTS
from international import NoRedirect
def evaluate(inventory,contact):
    result={"suppression":"unknown","reasons":[],"contact_found":contact is not None,"legal_basis_verified":False,"send_authorized":False,"crm_write_authorized":False}
    lists=inventory.get("lists",[]);count=inventory.get("count")
    dn=[r.get("id") for r in lists if r.get("name")==LISTS[-1]]
    if type(count) is not int or count!=len(lists) or len(dn)!=1 or type(dn[0]) is not int:
        result["reasons"].append("DNC_LIST_UNVERIFIED");return result
    if contact is None:result["reasons"].append("CONTACT_NOT_FOUND");return result
    memberships=contact.get("listIds");unsub=contact.get("listUnsubscribed");blocked=contact.get("emailBlacklisted")
    if blocked is True:result["reasons"].append("EMAIL_BLACKLISTED")
    if isinstance(memberships,list) and dn[0] in memberships:result["reasons"].append("DO_NOT_CONTACT_LIST")
    if isinstance(unsub,list) and unsub:result["reasons"].append("LIST_UNSUBSCRIPTION_REVIEW")
    if result["reasons"]:result["suppression"]="blocked_or_review_required";return result
    if blocked is not False or type(memberships) is not list or type(unsub) is not list or not all(type(v) is int for v in memberships+unsub):
        result["reasons"].append("SUPPRESSION_FIELDS_INCOMPLETE");return result
    if "consentGroups" in contact and contact["consentGroups"]:
        result["reasons"].append("CONSENT_GROUPS_REQUIRE_MANUAL_REVIEW");return result
    result["suppression"]="no_block_in_checked_fields"
    result["reasons"].append("LEGAL_BASIS_AND_CHANNEL_STILL_REQUIRE_REVIEW")
    return result
def inspect(key,contact_id):
    if not isinstance(contact_id,str) or not re.fullmatch(r"[1-9][0-9]{0,17}",contact_id):raise ValueError("CONTACT_ID")
    inv=get(key,"/contacts/lists?limit=50&offset=0")
    u=BASE+"/contacts/"+contact_id+"?identifierType=contact_id"
    req=urllib.request.Request(u,headers={"api-key":key,"Accept":"application/json","User-Agent":"432-GFI/0.9"},method="GET")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
            b=res.read(1000001)
            if len(b)>1000000:raise ValueError("RESPONSE_SIZE")
            d=json.loads(b)
    except urllib.error.HTTPError as ex:
        if ex.code==404:d=None
        else:raise ValueError("CONTACT_LOOKUP_FAILED") from None
    if d is not None and (type(d.get("id")) is not int or str(d["id"])!=contact_id):raise ValueError("CONTACT_ID_MISMATCH")
    return evaluate(inv,d)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--env-file",type=Path);a=p.parse_args()
    import sys
    if not sys.stdin.isatty() or not sys.stdout.isatty():raise SystemExit("INTERACTIVE_OWNER_TERMINAL_REQUIRED")
    contact_id=input("Existing Brevo contact ID: ").strip()
    try:print(json.dumps(inspect(load_key(a.env_file),contact_id),indent=2))
    except Exception:print(json.dumps({"suppression":"unknown","reason":"LOOKUP_FAILED","send_authorized":False,"crm_write_authorized":False}));raise SystemExit(2)
if __name__=="__main__":main()
