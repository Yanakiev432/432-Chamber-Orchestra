"""Frozen first-party annual-report extraction; no sponsor score or owner review inferred."""
import argparse,hashlib,json,re,shutil,subprocess
from pathlib import Path
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot
ROOT=Path(__file__).resolve().parent
URL="https://www.unicreditbulbank.bg/media/filer_public/45/41/4541ac5d-8f96-473f-8ee4-fb18e0ac2907/ucb-annual-report-2025-bg.pdf"
PIN="35f5f5144906efcb4c7aaf563b58638668daa66b0faa004e4b3ea1708fedaa2e"
SUBJECT=("BG","EIK","831919536")
SCHEMA_F="""
CREATE TABLE IF NOT EXISTS financial_fact(
 evidence_id TEXT NOT NULL REFERENCES funding_evidence(id), metric TEXT NOT NULL
 CHECK(metric IN ('revenue','profit','assets','cash','operating_cash_flow','donations')),
 period_end TEXT NOT NULL,currency TEXT NOT NULL,amount TEXT NOT NULL,
 PRIMARY KEY(evidence_id,metric,period_end,currency));
"""
def file_sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def parse(text):
    if not all(s in text for s in ("ИЗБРАНИ ФИНАНСОВИ ПОКАЗАТЕЛИ (ИНДИВИДУАЛЕН ОТЧЕТ)","В хиляди лева","Годишен отчет на УниКредит Булбанк 2025")):raise ValueError("REPORT_SCOPE")
    if len(re.findall(r"(?m)^\s*2025\s+2024\s*$",text))!=1:raise ValueError("YEAR_COLUMNS")
    out=[]
    for label,metric in (("Нетна печалба","profit"),("Активи","assets")):
        matches=re.findall(r"(?m)^\s*"+label+r"\s{2,}([0-9]{1,3}(?: [0-9]{3})*)\s{2,}([0-9]{1,3}(?: [0-9]{3})*)\s{2,}",text)
        if len(matches)!=1:raise ValueError("AMBIGUOUS_"+metric)
        for year,n in zip((2025,2024),matches[0]):
            out.append((metric,str(year)+"-12-31","BGN",str(int(n.replace(" ",""))*1000)))
    return out
def ingest(c,p):
    p=Path(p)
    if p.name!="ucb-annual-2025-bg-"+PIN+".pdf" or file_sha(p)!=PIN:raise ValueError("PDF_PIN")
    exe=shutil.which("pdftotext")
    if not exe:raise ValueError("POPPLER_REQUIRED")
    text=subprocess.check_output([exe,"-f","3","-l","3","-layout","-enc","UTF-8",str(p),"-"],timeout=30).decode("utf-8")
    rows=parse(text)
    with c:
        sid,_=begin_snapshot(c,"ucb_annual_report_2025_bg",PIN,4)
        eid=sid+":p3"
        claim=json.dumps({"snapshot_id":sid,"source_sha256":PIN,"page":3,"scope":"individual_nonconsolidated","source_unit":"thousand BGN","extraction":"exact report page text; owner financial review pending","financial_capacity_score":None,"sponsorship_budget_known":False},sort_keys=True)
        record=(eid,*SUBJECT,URL+"#page=3","2026-12-18T07:25:00+00:00","financial",claim,"unreviewed")
        c.execute("INSERT OR IGNORE INTO funding_evidence VALUES(?,?,?,?,?,?,?,?,?)",record)
        existing=tuple(c.execute("SELECT * FROM funding_evidence WHERE id=?",(eid,)).fetchone())
        if existing[:-1]!=record[:-1]:raise ValueError("EVIDENCE_CONFLICT")
        for r in rows:
            c.execute("INSERT OR IGNORE INTO financial_fact VALUES(?,?,?,?,?)",(eid,*r))
            if tuple(c.execute("SELECT metric,period_end,currency,amount FROM financial_fact WHERE evidence_id=? AND metric=? AND period_end=? AND currency=?",(eid,*r[:3])).fetchone())!=r:raise ValueError("FACT_CONFLICT")
    return {"subject":list(SUBJECT),"source_sha256":PIN,"facts":[dict(zip(("metric","period_end","currency","amount"),r)) for r in rows],"review_state":existing[-1],"qualified":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--pdf",required=True,type=Path);a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+SCHEMA_F);print(json.dumps(ingest(c,a.pdf),indent=2))
if __name__=="__main__":main()
