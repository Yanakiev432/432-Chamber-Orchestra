"""EUR project cash budget and no-unfunded-commitment gate, independent of grant selection."""
import re
from decimal import Decimal
from datetime import date
def cents(v):
    if not isinstance(v,str) or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?",v):raise ValueError("MONEY")
    return int(Decimal(v)*100)
def euros(n):return format(Decimal(n)/100,".2f")
def iso(s):
    if type(s) is not str or date.fromisoformat(s).isoformat()!=s:raise ValueError("DATE")
    return s
def calc(costs,receipts,asof):
    iso(asof)
    if type(costs) is not list or type(receipts) is not list or len(costs)>200 or len(receipts)>200:raise ValueError("ROWS")
    seen=set();flows={};unpriced=0;total=0;received=0;promised=0
    def add(day,delta):flows[day]=flows.get(day,0)+delta
    for r in costs:
        if type(r) is not dict or set(r)!={"id","label","due","quantity","unit_eur","quote_ref"}:raise ValueError("COST_FIELDS")
        if not isinstance(r["id"],str) or not r["id"] or r["id"] in seen or not isinstance(r["label"],str) or not r["label"]:raise ValueError("COST_ID")
        seen.add(r["id"]);due=iso(r["due"]);q=r["quantity"]
        if type(q) is not int or not 1<=q<=100000:raise ValueError("QUANTITY")
        if r["unit_eur"] is None or not isinstance(r["quote_ref"],str) or not r["quote_ref"].strip():unpriced+=1;continue
        n=cents(r["unit_eur"])*q;total+=n;add(max(due,asof),-n)
    for r in receipts:
        if type(r) is not dict or set(r)!={"id","amount_eur","date","state","evidence_ref"}:raise ValueError("FUND_FIELDS")
        if not isinstance(r["id"],str) or not r["id"] or r["id"] in seen:raise ValueError("FUND_ID")
        seen.add(r["id"]);day=iso(r["date"]);n=cents(r["amount_eur"])
        if r["state"] not in ("received","pledged","expected"):raise ValueError("FUND_STATE")
        if not isinstance(r["evidence_ref"],str) or not r["evidence_ref"].strip():raise ValueError("FUND_EVIDENCE")
        if r["state"]=="received":
            if day>asof:raise ValueError("FUTURE_RECEIPT")
            received+=n;add(asof,n)
        else:promised+=n
    balance=0;shortfall=0
    for day,n in sorted(flows.items()):
        balance+=n;shortfall=max(shortfall,-balance)
    complete=bool(costs) and unpriced==0
    return {"currency":"EUR","known_cost_eur":euros(total),"unknown_cost_lines":unpriced,"budget_complete":complete,
       "reported_received_eur":euros(received),"pledged_or_expected_eur":euros(promised),
       "unfunded_known_cost_eur":euros(shortfall),"cash_coverage_if_inputs_verified":complete and shortfall==0,
       "evidence_validation":"owner_supplied_inputs_not_independently_verified","spend_authorized":False,"submission_authorized":False}
