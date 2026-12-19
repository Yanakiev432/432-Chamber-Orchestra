"""Convert existing v1.3 sanitized preflight reports to provenance-linked observations.
No private rows, credentials, accounting entries, or external requests.
"""
import argparse, datetime as dt, hashlib, json, re
from decimal import Decimal
from pathlib import Path

PATREON="432-patreon-csv-structure-preflight/1.3"
BANDCAMP="432-bandcamp-raw-pii-safe-preflight/1.3"
MONEY=re.compile(r"-?(?:0|[1-9][0-9]{0,15})\.[0-9]{2}")
SHA=re.compile(r"[a-f0-9]{64}")
MONTH=re.compile(r"[0-9]{4}-(?:0[1-9]|1[0-2])")
CUR=re.compile(r"[A-Z]{3}")
class Invalid(ValueError): pass
def valid(pattern,x):
    return isinstance(x,str) and pattern.fullmatch(x) is not None
def amount(x):
    if not valid(MONEY,x): raise Invalid("AMOUNT_INVALID")
    return format(Decimal(x),".2f")
def normalize(report, report_sha):
    if not isinstance(report,dict) or not valid(SHA,report_sha): raise Invalid("SOURCE_INVALID")
    schema=report.get("schema")
    if schema==PATREON:
        source="patreon"; calendar="America/Los_Angeles"
        if report.get("status")!="CSV_STRUCTURE_ONLY_SOURCE_AUTHENTICITY_AND_BANK_UNVERIFIED": raise Invalid("STATUS_INVALID")
        inp=report.get("inputs")
        if not isinstance(inp,dict) or set(inp)!={"payouts","earnings","transactions"}: raise Invalid("PROVENANCE_REQUIRED")
        groups=[
            ("earnings_by_month","month_pt",{"gross_earnings":"gross_earnings","net_earnings":"reported_net_earnings"}),
            ("payouts_by_month","month_pt",{"finalized_earnings":"finalized_earnings","withdrawals_gross":"withdrawals_gross","payout_fees":"payout_fees","sent_to_payout_account":"reported_payout_sent"})]
    elif schema==BANDCAMP:
        source="bandcamp"; calendar="UTC"
        if report.get("status")!="RAW_ONLY_NOT_OFFICIAL_PAYOUT_STATEMENT_OR_BANK_VERIFIED": raise Invalid("STATUS_INVALID")
        inp={"raw":report.get("input")}
        groups=[("by_month_currency","month_utc",{"gross_ex_tax":"gross_digital_sales_ex_tax","reported_sale_net":"reported_sale_net_partial","reported_reversal_net":"reported_reversal_net","bandcamp_reported_payout_received":"reported_payout_received"})]
    else: raise Invalid("SCHEMA_INVALID")
    hashes={}
    for kind,meta in inp.items():
        if not isinstance(meta,dict) or not valid(SHA,meta.get("sha256")) or type(meta.get("rows")) is not int or meta["rows"]<1: raise Invalid("PROVENANCE_INVALID")
        hashes[kind]=meta["sha256"]
    warnings=report.get("warnings")
    if not isinstance(warnings,list): raise Invalid("WARNINGS_INVALID")
    rows=[]; seen=set()
    for group,month_key,fields in groups:
        data=report.get(group)
        if not isinstance(data,list): raise Invalid("GROUP_INVALID")
        for r in data:
            if not isinstance(r,dict): raise Invalid("ROW_INVALID")
            month=r.get(month_key); currency=r.get("currency")
            if not valid(MONTH,month) or month[:4]=="0000" or not valid(CUR,currency): raise Invalid("PERIOD_OR_CURRENCY_INVALID")
            for key,metric in fields.items():
                if key not in r: raise Invalid("METRIC_MISSING")
                # Reported zero for an absent Bandcamp cohort is not evidence.
                if source=="bandcamp":
                    cohort={"gross_ex_tax":"sale_lines","reported_sale_net":"known_sale_net_lines","reported_reversal_net":"reversal_lines","bandcamp_reported_payout_received":"payout_lines"}[key]
                    n=r.get(cohort)
                    if type(n) is not int or n<0: raise Invalid("COHORT_INVALID")
                    # Reversal net can be blank in raw rows; do not emit it as a financial observation.
                    if n==0 or key=="reported_reversal_net": continue
                identity=(month,currency,metric)
                if identity in seen: raise Invalid("DUPLICATE_OBSERVATION")
                seen.add(identity)
                rows.append({"period":month,"currency":currency,"metric":metric,"amount":amount(r[key]),"calendar":calendar,
                             "status":"reported_unverified","bank_settlement_verified":False})
    return {"schema":"432-revenue-observations/1","source":source,"report_sha256":report_sha,
            "source_hashes":hashes,"warning_count":len(warnings),"observations":sorted(rows,key=lambda x:(x["period"],x["currency"],x["metric"])),
            "accounting_ready":False,"public_release_approved":False}
def read(p):
    if p.stat().st_size>8*1024*1024: raise Invalid("REPORT_SIZE")
    raw=p.read_bytes()
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise Invalid("DUPLICATE_JSON_KEY")
            d[k]=v
        return d
    return normalize(json.loads(raw,object_pairs_hook=unique),hashlib.sha256(raw).hexdigest())
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("report",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    try:
        result=read(a.report)
        import os
        fd=os.open(a.out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(result,f,indent=2);f.write("\n")
        print("OBSERVATIONS_PASS",len(result["observations"]))
    except (Invalid,OSError,ValueError,TypeError):
        print("OBSERVATIONS_FAIL");raise SystemExit(1)
