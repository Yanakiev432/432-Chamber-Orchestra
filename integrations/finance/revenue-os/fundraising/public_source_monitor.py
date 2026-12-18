"""Bounded public policy drift detector; does not renew or qualify a route."""
import argparse,hashlib,json
from pathlib import Path
from datetime import datetime,timezone
from proposal_desk import Visible,checked,norm
from applicant_dossier import ROOT
from international import fetch
def text_hash(data):
    p=Visible();p.feed(data.decode("utf-8-sig"));p.close()
    return hashlib.sha256(norm(" ".join(p.parts)).encode()).hexdigest()
def compare(source,old,new):
    checked(old,source)
    raw_changed=hashlib.sha256(old).digest()!=hashlib.sha256(new).digest()
    try:checked(new,source)
    except (ValueError,UnicodeError):return {"state":"review_required_marker_missing","raw_changed":raw_changed}
    return {"state":"review_required_text_changed" if text_hash(old)!=text_hash(new) else "unchanged_visible_text","raw_changed":raw_changed}
def run(rawdir):
    config=json.loads((ROOT/"proposal_routes.json").read_text(encoding="utf-8"));out=[]
    for s in config["sources"]:
        key=s["key"];fs=list(rawdir.glob("proposal_"+key+"-*.html"))
        r={"source_key":key,"url":s["url"]}
        try:
            if len(fs)!=1:raise ValueError("BASELINE")
            old=fs[0].read_bytes()
            if not fs[0].name.endswith(hashlib.sha256(old).hexdigest()+".html"):raise ValueError("BASELINE_HASH")
            new=fetch(s["url"]);r.update(compare(s,old,new))
        except Exception:r.update(state="unavailable_or_unverified",raw_changed=None)
        out.append(r)
    return {"observed_at":datetime.now(timezone.utc).isoformat(),"sources":out,"route_review_renewed":False,"eligibility_changed":False,"network_writes":0,"paid_api_used":False}
if __name__=="__main__":print(json.dumps(run(ROOT/"state/raw"),indent=2))
