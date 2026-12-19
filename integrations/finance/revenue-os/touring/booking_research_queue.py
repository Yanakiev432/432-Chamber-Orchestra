"""Read-only operational triage, not a ranking of booking probability."""
import datetime as dt
import json
from pathlib import Path
from brain_domain import read_connection
from opportunity_review import latest as latest_reviews

ROOT=Path(__file__).resolve().parent
def classify(r):
    role=r["role"]; fit=r["artistic_fit"]; level=r["evidence_level"]
    if role=="municipal_referral": return "referral_only"
    if fit=="peer_model_only": return "peer_research_only"
    if level=="directory_only": return "verify_current_identity"
    if fit=="sacred_program_review": return "sacred_program_review"
    if r["fee_direction"]=="payable_by_artist": return "artist_risk_review"
    if fit=="classical_instrumental" and level=="official_application": return "presenter_application"
    if fit=="classical_instrumental" and level=="official_agency": return "agency_roster_review"
    if fit=="classical_instrumental" and role=="local_promoter" and level=="official_concert_activity": return "presenter_terms_review"
    return "general_qualification"
ACTIONS={
 "presenter_application":"Recheck current application and season cycle; prepare programme and request fee/contract conditions.",
 "presenter_terms_review":"Verify contracting presenter, suitable dates, stage and budget for a paid guest engagement.",
 "agency_roster_review":"Verify current instrumental roster and whether external artists are considered.",
 "artist_risk_review":"Obtain written rental/settlement terms and downside budget before any commitment.",
 "sacred_program_review":"Confirm permitted repertoire, ensemble size and whether artist payment is possible.",
 "verify_current_identity":"Verify active legal/operator identity from direct official source.",
 "referral_only":"Identify actual local concert buyers; municipality is not presumed a buyer.",
 "peer_research_only":"Study model; do not treat peer as a booking buyer.",
 "general_qualification":"Resolve artistic fit and actual booking/contracting authority."
}
REVIEW_BUCKET={"open_application":"presenter_application","professional_collaboration":"professional_collaboration","local_collaboration":"local_collaboration","small_ensemble_review":"small_ensemble_review","artistic_mismatch_review":"artistic_mismatch_review","source_recheck":"source_recheck"}
ORDER={k:i for i,k in enumerate(("presenter_application","professional_collaboration","presenter_terms_review","local_collaboration","small_ensemble_review","agency_roster_review","artist_risk_review","sacred_program_review","general_qualification","source_recheck","artistic_mismatch_review","verify_current_identity","referral_only","peer_research_only"))}
PROTECTED_BUCKETS={"artist_risk_review","sacred_program_review","referral_only","peer_research_only"}
def has_table(c,name):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone() is not None
def review_overlay(c,asof):
    out={}
    if has_table(c,"itbs_regional_seed_batch"):
        for row in c.execute("SELECT payload_json FROM itbs_regional_seed_batch ORDER BY id"):
            d=json.loads(row[0]); day=dt.date.fromisoformat(d["observed_date"])
            if day>asof:continue
            for item in d["records"]:
                out[item["key"]+"-research"]={"observed_date":d["observed_date"],"url":item["source"],"access":item["access"],"route":item["route"],"observation":item["qualification"],"next_action":item["next_action"],"origin":"regional_seed"}
    if has_table(c,"itbs_opportunity_review"):
        for item in latest_reviews(c,asof):
            prior=out.get(item["opportunity_id"])
            if prior is None or item["observed_date"]>=prior["observed_date"]:
                out[item["opportunity_id"]]={k:item[k] for k in ("observed_date","url","access","route","observation","next_action")}
                out[item["opportunity_id"]]["origin"]="dated_review"
    return out
def report(c,asof):
    sql="""SELECT p.id,p.organization_id,p.venue_label,p.country,p.locality,p.application_url,p.evidence_url,p.observed_date,p.evidence_level,p.fee_direction,p.booking_status,o.name,o.role,a.artistic_fit,a.admission_model
    FROM opportunity p JOIN organization o ON o.id=p.organization_id
    LEFT JOIN artistic_profile a ON a.opportunity_id=p.id
    WHERE p.booking_status='research_only' ORDER BY p.id"""
    c.row_factory=__import__("sqlite3").Row
    reviews=review_overlay(c,asof)
    rows=[]
    for rec in c.execute(sql):
        r=dict(rec)
        observed=dt.date.fromisoformat(r["observed_date"][:10])
        if observed>asof:continue
        base_bucket=classify(r);bucket=base_bucket;action=ACTIONS[bucket]
        review=reviews.get(r["id"])
        if review and dt.date.fromisoformat(review["observed_date"])>=observed:
            if base_bucket not in PROTECTED_BUCKETS:
                bucket=REVIEW_BUCKET[review["route"]];action=review["next_action"]
            observed=dt.date.fromisoformat(review["observed_date"])
        else:
            review=None
        r.update(queue=bucket,base_queue=base_bucket,latest_review=review,next_action=action,evidence_age_days=(asof-observed).days,
                 current_source_recheck_required=True,bookable=False,
                 missing_gates=["current presenter willingness","programme and stage fit","date availability","written fee and terms","full costs and financing","contract and legal review"])
        rows.append(r)
    rows.sort(key=lambda r:(ORDER[r["queue"]],r["country"],r["locality"] or "",r["id"]))
    counts={k:sum(r["queue"]==k for r in rows) for k in ORDER}
    venues=[]
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='itbs_venue_qualification_evidence'").fetchone():
        for rec in c.execute("SELECT payload_json FROM itbs_venue_qualification_evidence ORDER BY venue_id"):
            r=json.loads(rec[0])
            if dt.date.fromisoformat(r["observed_date"])>asof:continue
            venues.append({"id":r["id"],"name":r["name"],"city":r["city"],"route":r["route"],
                "source":r["source"],"channel":r["channel"],"published_capacity":r["capacity"],
                "organization_id":r["organization_id"],"bookable":False,
                "next_action":"Verify current programming authority, stage/capacity configuration, fee direction and written terms."})
    return {"as_of":asof.isoformat(),"scope":"operational research queue; not qualification, ranking probability or authorization",
            "queue_counts":counts,"research_records":len(rows),"records":rows,"venue_records":venues,
            "note":"Multiple rooms may share one programmer; venue records are not additional unique buyers. No messages sent."}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--as-of",required=True);a=p.parse_args()
    with read_connection(ROOT/"state"/"touring.sqlite3") as c:
        print(json.dumps(report(c,dt.date.fromisoformat(a.as_of)),ensure_ascii=False,indent=2))
