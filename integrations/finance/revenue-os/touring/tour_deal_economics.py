"""Exact EUR minor-unit scenario for heterogeneous tour stops.

Not a quotation or market forecast. A guaranteed fee is either fixed, an
additional payment, or a floor against ticket share; never implicitly both.
"""
from decimal import Decimal, ROUND_FLOOR
import json
from pathlib import Path

MODES={"fixed_fee","organizer_funded_free","minimum_against_share",
       "additional_fee_plus_share","net_receipts_share","artist_led_rental",
       "voluntary_collection"}
def nonnegative(x):
    if type(x) is not int or x<0 or x>10**12: raise ValueError("NONNEGATIVE_INTEGER_MINOR_REQUIRED")
    return x
def basis_points(x):
    if type(x) is not int or not 0<=x<=10000:raise ValueError("INVALID_BPS")
    return x
def money_share(x,bps):
    return int((Decimal(x)*Decimal(bps)/Decimal(10000)).to_integral_value(rounding=ROUND_FLOOR))
def exact(obj,keys):
    if type(obj) is not dict or set(obj)!=set(keys):raise ValueError("FIELDS")
def costs(items):
    if type(items) is not list: raise ValueError("COST_LIST")
    seen=set();total=0
    for item in items:
        exact(item,("id","minor"))
        key=item["id"]
        if not isinstance(key,str) or not key or key in seen: raise ValueError("DUPLICATE_COST")
        seen.add(key);total+=nonnegative(item["minor"])
    return total,seen
def validate_stop(s):
    exact(s,("id","mode","capacity","paid_audience","ticket_minor","fee_minor","share_bps","ticket_deduction_bps","ticket_deduction_fixed_minor","artist_costs"))
    if not isinstance(s["id"],str) or not s["id"]:raise ValueError("STOP_ID")
    if s["mode"] not in MODES:raise ValueError("MODE")
    for k in ("capacity","paid_audience","ticket_minor","fee_minor","ticket_deduction_fixed_minor"):nonnegative(s[k])
    for k in ("share_bps","ticket_deduction_bps"):basis_points(s[k])
    costs(s["artist_costs"])
    if s["paid_audience"]>s["capacity"]:raise ValueError("CAPACITY")
    mode=s["mode"]
    if mode in ("fixed_fee","organizer_funded_free","voluntary_collection"):
        if any(s[k] for k in ("share_bps","ticket_deduction_bps","ticket_deduction_fixed_minor")):raise ValueError("NON_TICKET_TERMS")
        if mode!="fixed_fee" and (s["ticket_minor"] or s["paid_audience"]):raise ValueError("FREE_NOT_TICKET")
        if mode=="voluntary_collection" and s["fee_minor"]:raise ValueError("DONATION_NOT_GUARANTEE")
    elif mode in ("net_receipts_share","artist_led_rental") and s["fee_minor"]:raise ValueError("FEE_NOT_ALLOWED")
    if mode=="artist_led_rental" and s["share_bps"]!=10000:raise ValueError("ARTIST_SHARE_REQUIRED")
    if mode in ("minimum_against_share","additional_fee_plus_share","net_receipts_share","artist_led_rental") and (not s["capacity"] or not s["ticket_minor"]):raise ValueError("TICKET_INPUT_REQUIRED")
def stop_result(s,audience):
    validate_stop(s)
    if type(audience) is not int or not 0<=audience<=s["capacity"]:raise ValueError("AUDIENCE")
    mode=s["mode"];gross=audience*s["ticket_minor"]
    # Organizer deductions are a separate agreed settlement basis, not artist costs.
    deductions=min(gross,money_share(gross,s["ticket_deduction_bps"])+s["ticket_deduction_fixed_minor"])
    share=money_share(gross-deductions,s["share_bps"])
    fee=s["fee_minor"]
    if mode in ("fixed_fee","organizer_funded_free"):income=fee
    elif mode=="minimum_against_share":income=max(fee,share)
    elif mode=="additional_fee_plus_share":income=fee+share
    elif mode=="voluntary_collection":income=0
    else:income=share
    artist_cost=costs(s["artist_costs"])[0]
    return {"id":s["id"],"mode":mode,"audience":audience,"gross_ticket_minor":gross,
            "organizer_deductions_minor":deductions,"artist_share_minor":share,"fee_assumption_minor":fee,
            "artist_income_minor":income,"artist_cost_minor":artist_cost,
            "artist_balance_before_shared_minor":income-artist_cost}
def evaluate(doc):
    exact(doc,("currency","basis","shared_costs","stops"))
    if doc["currency"]!="EUR" or doc["basis"]!="hypothetical_scenario":raise ValueError("ONLY_HYPOTHETICAL_EUR")
    shared,seen=costs(doc["shared_costs"])
    stops=doc["stops"]
    if type(stops) is not list or not 1<=len(stops)<=50:raise ValueError("STOP_COUNT")
    ids=set()
    for s in stops:
        validate_stop(s)
        if s["id"] in ids:raise ValueError("DUPLICATE_STOP")
        ids.add(s["id"])
        _,local=costs(s["artist_costs"])
        if seen&local:raise ValueError("DUPLICATE_COST_ACROSS_TOUR")
        seen|=local
    def scenario(kind):
        results=[]
        for s in stops:
            a={"expected":s["paid_audience"],"half_expected":s["paid_audience"]//2,"zero":0,"full":s["capacity"]}[kind]
            if s["mode"] in ("organizer_funded_free","voluntary_collection"):a=0
            results.append(stop_result(s,a))
        income=sum(r["artist_income_minor"] for r in results)
        local=sum(r["artist_cost_minor"] for r in results)
        return {"stops":results,"artist_income_minor":income,"total_artist_cost_minor":local+shared,"balance_minor":income-local-shared}
    return {"currency":"EUR","basis":"hypothetical_scenario","scenarios":{k:scenario(k) for k in ("expected","half_expected","zero","full")},
            "decision":"NO_COMMITMENT","limitations":["All fees and costs are assumptions, not confirmed terms.","Voluntary collections contribute zero to financing until evidenced.","Published venue capacity is not automatically saleable capacity.","Organizer deductions and artist expenses must not overlap; no tax or insurance conclusion.","Cash timing, signed contract and legal review are separate existing ITBS gates."]}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("scenario",type=Path);a=p.parse_args()
    print(json.dumps(evaluate(json.loads(a.scenario.read_text(encoding="utf-8"))),ensure_ascii=False,indent=2))
