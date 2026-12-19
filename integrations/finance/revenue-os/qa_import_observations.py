"""Disposable PostgreSQL 18 QA only. No production writes or provider calls."""
import copy
import concurrent.futures
import json
import pathlib
import secrets
import subprocess
import tempfile
from import_observations import prepare, qa_import, ImportRejected
from test_observations import pat, band

ROOT=pathlib.Path(__file__).resolve().parent
DB="revenue_432_import_qa_"+secrets.token_hex(6)
C=frozenset({"EUR","USD"})
checks={}
created=False
def psql(db, sql=None, file=None):
    cmd=["/usr/bin/psql","-X","-w","-qAt","-h","/var/run/postgresql","-d",db,"-v","ON_ERROR_STOP=1"]
    cmd+=["-f",str(file)] if file else ["-c",sql]
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=40)
    if p.returncode:
        raise RuntimeError("QA_SQL_FAILED")
    return p.stdout.strip()
def check(name,condition):
    checks[name]=bool(condition)
    if not condition: raise AssertionError(name)
def rejected(name,fn,reason=None):
    try:fn()
    except ImportRejected as e:check(name, reason is None or str(e)==reason)
    else:check(name,False)
def call(r):return qa_import(r,DB,C,r["report_sha256"])
def counts():
    return psql(DB,"SELECT (SELECT count(*) FROM revenue_432.source_report),(SELECT count(*) FROM revenue_432.reported_observation),(SELECT count(*) FROM revenue_432.reviewed_observation),(SELECT count(*) FROM revenue_432.settlement_match);")
def main():
    global created
    prod_before=psql("revenue_432","SELECT (SELECT count(*) FROM revenue_432.source_report),(SELECT count(*) FROM revenue_432.reported_observation);")
    with tempfile.TemporaryDirectory(prefix="revenue-import-qa-") as d:
        path=pathlib.Path(d)/"synthetic.json"
        path.write_text(json.dumps(pat()),encoding="utf-8")
        a=prepare(path,C)
        check("plan_6_rows",len(a["observations"])==6 and a["accounting_ready"] is False)
        rejected("unknown_currency_denied",lambda:prepare(path,{"EUR"}),"ROW_INVALID_OR_CURRENCY_NOT_APPROVED")
        rejected("production_write_disabled",lambda:qa_import(a,"revenue_432",C,a["report_sha256"]),"LIVE_IMPORT_NOT_ENABLED")
        rejected("expected_hash_guard",lambda:qa_import(a,DB,C,"b"*64),"EXPECTED_HASH_MISMATCH")
        path.write_text('{"schema":"x","schema":"y"}',encoding="utf-8")
        rejected("duplicate_json_keys",lambda:prepare(path,C),"DUPLICATE_JSON_KEY")
        path.write_text('{"extra":NaN}',encoding="utf-8")
        rejected("nonfinite_json",lambda:prepare(path,C),"NONFINITE_JSON")
        path.write_text("x"*(8*1024*1024+1),encoding="utf-8")
        rejected("bounded_read",lambda:prepare(path,C),"REPORT_SIZE")
        psql("postgres","CREATE DATABASE "+DB+" TEMPLATE template0 ALLOW_CONNECTIONS false;")
        created=True
        psql("postgres","REVOKE ALL ON DATABASE "+DB+" FROM PUBLIC; ALTER DATABASE "+DB+" ALLOW_CONNECTIONS true;")
        for filename in ["001_evidence.sql","002_settlement.sql","003_exact_amount.sql","004_observation_review_history.sql","005_settlement_review_history.sql"]:
            psql(DB,file=ROOT/filename)
        check("empty_qa",counts()=="0|0|0|0")
        check("first_insert",call(a)["status"]=="CREATED" and counts()=="1|6|0|0")
        check("repeat_noop",call(a)["status"]=="NOOP" and counts()=="1|6|0|0")
        b=copy.deepcopy(a);b["observations"][0]["amount"]="99.99"
        rejected("conflicting_amount",lambda:call(b),"IMPORT_CONFLICT")
        b=copy.deepcopy(a);b["warning_count"]=3
        rejected("conflicting_metadata",lambda:call(b),"IMPORT_CONFLICT")
        b=copy.deepcopy(a);b["source_hashes"]["earnings"]="f"*64
        rejected("conflicting_provenance",lambda:call(b),"IMPORT_CONFLICT")
        b=copy.deepcopy(a);b["observations"].pop()
        rejected("missing_row_conflict",lambda:call(b),"IMPORT_CONFLICT")
        b=copy.deepcopy(a);b["observations"].append(copy.deepcopy(b["observations"][0]))
        rejected("duplicate_row_rejected",lambda:call(b),"DUPLICATE_ROW")
        b=copy.deepcopy(a);b["observations"][0]["bank_settlement_verified"]=True
        rejected("false_settlement_claim_rejected",lambda:call(b),"ROW_INVALID_OR_CURRENCY_NOT_APPROVED")
        b=copy.deepcopy(a);b["observations"][0]["amount"]="1.234"
        rejected("overprecision_rejected",lambda:call(b),"ROW_INVALID_OR_CURRENCY_NOT_APPROVED")
        check("conflicts_unchanged",counts()=="1|6|0|0")
        path.write_text(json.dumps(band()),encoding="utf-8")
        b=prepare(path,C)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(call,[b,b]))
        check("concurrent_insert_one_noop",sorted(x["status"] for x in outcomes)==["CREATED","NOOP"] and counts()=="2|7|0|0")
        path.write_text(json.dumps(dict(pat(),warnings=["synthetic revision"])),encoding="utf-8")
        c=prepare(path,C)
        check("competing_revision_retained",call(c)["status"]=="CREATED" and counts()=="3|13|0|0")
        # Induce a genuine SQL constraint failure after source insert; transaction must roll back.
        psql(DB,"ALTER TABLE revenue_432.reported_observation ADD CONSTRAINT qa_fail CHECK(amount <> 99.99);")
        b=copy.deepcopy(c);b["report_sha256"]="d"*64;b["observations"][0]["amount"]="99.99"
        rejected("sql_failure",lambda:call(b),"IMPORT_FAILED_OR_UNKNOWN")
        check("atomic_rollback",counts()=="3|13|0|0")
        check("no_review_events",psql(DB,"SELECT count(*) FROM revenue_432.observation_review_event;")=="0")
        check("no_settlement_review_events",psql(DB,"SELECT count(*) FROM revenue_432.settlement_review_event;")=="0")
        check("no_reviewed_figures",psql(DB,"SELECT (SELECT count(*) FROM revenue_432.reviewed_reported_metrics)+(SELECT count(*) FROM revenue_432.reviewed_settlement_monthly);")=="0")
        check("production_unchanged",psql("revenue_432","SELECT (SELECT count(*) FROM revenue_432.source_report),(SELECT count(*) FROM revenue_432.reported_observation);")==prod_before)
try:
    main()
finally:
    if created:
        psql("postgres","DROP DATABASE "+DB+";")
    check("temporary_db_removed",psql("postgres","SELECT count(*) FROM pg_database WHERE datname='"+DB+"';")=="0")
    print(json.dumps({"checks":checks,"passed":sum(checks.values()),"total":len(checks),"production_import_enabled":False,"synthetic_only":True},sort_keys=True))
