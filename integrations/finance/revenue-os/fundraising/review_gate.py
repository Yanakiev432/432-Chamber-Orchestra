"""Bind fit inputs to trusted reviewed database evidence. Never grants outreach authority."""
import json
from datetime import datetime,timezone,timedelta
from qualification import DIMENSIONS,assess_fit,validate_url
def strict_claim(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("DUPLICATE_CLAIM")
            d[k]=v
        return d
    def bad(s):raise ValueError("NONFINITE")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def bound(c,subject,evidence_id,kind,asof):
    if not isinstance(evidence_id,str) or not evidence_id or len(evidence_id)>500:raise ValueError("EVIDENCE_ID")
    r=c.execute("SELECT jurisdiction,scheme,identifier,source_url,observed_at,claim_type,claim,review_state FROM funding_evidence WHERE id=?",(evidence_id,)).fetchone()
    if r is None or tuple(r[:3])!=subject or r[5]!=kind or r[7]!="verified":raise ValueError("EVIDENCE_NOT_REVIEWED_FOR_SUBJECT")
    validate_url(r[3]);observed=datetime.fromisoformat(r[4].replace("Z","+00:00"))
    if observed.tzinfo is None or not asof-timedelta(days=90)<=observed<=asof:raise ValueError("EVIDENCE_STALE_OR_FUTURE")
    d=strict_claim(r[6])
    if type(d) is not dict or not isinstance(d.get("rationale"),str) or not d["rationale"].strip():raise ValueError("RATIONALE")
    return d
def reviewed_fit(c,subject,dimension_evidence,risk_evidence,asof):
    if type(subject) is not tuple or len(subject)!=3 or not all(isinstance(s,str) and s for s in subject):raise ValueError("SUBJECT")
    if not c.execute("SELECT 1 FROM entity WHERE jurisdiction=? AND scheme=? AND identifier=?",subject).fetchone():raise ValueError("UNKNOWN_SUBJECT")
    if not isinstance(asof,datetime) or asof.tzinfo is None:raise ValueError("AS_OF")
    if type(dimension_evidence) is not dict or set(dimension_evidence)!=set(DIMENSIONS):raise ValueError("FIT_SCHEMA")
    d={}
    for k,i in dimension_evidence.items():
        if i is None:d[k]=None;continue
        v=bound(c,subject,i,"fit:"+k,asof)
        if set(v)!={"score","rationale"} or type(v["score"]) is not int or not 1<=v["score"]<=5:raise ValueError("SCORE")
        d[k]={"score":v["score"],"evidence_id":i,"reviewed":True}
    risk="unknown"
    if risk_evidence is not None:
        v=bound(c,subject,risk_evidence,"risk",asof)
        if set(v)!={"state","rationale"} or v["state"] not in ("clear","blocked"):raise ValueError("RISK")
        risk=v["state"]
    r=assess_fit(d,risk)
    r.update(subject=list(subject),authority="trusted_local_review_rows_only",qualification_authorized=False)
    return r
