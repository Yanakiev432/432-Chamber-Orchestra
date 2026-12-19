"""Disposable PostgreSQL integration QA for append-only reported-observation decisions."""
import concurrent.futures
import json
import pathlib
import secrets
import subprocess

ROOT=pathlib.Path(__file__).resolve().parent
DB="revenue_432_review_qa_"+secrets.token_hex(6)
checks={}
created=False
def sql(db,statement=None,file=None,expect_error=False):
    a=["psql","-X","-w","-qAt","-h","/var/run/postgresql","-d",db,"-v","ON_ERROR_STOP=1"]
    a+=["-f",str(file)] if file else ["-c",statement]
    r=subprocess.run(a,text=True,capture_output=True,timeout=30)
    if expect_error:
        return r.returncode!=0
    if r.returncode:
        raise RuntimeError(r.stderr[:500])
    return r.stdout.strip()
def check(name,value):
    checks[name]=bool(value)
    if not value: raise AssertionError(name)
def h(c):return c*64
def count():
    return sql(DB,"SELECT count(*) FROM revenue_432.observation_review_event")
def view():
    return sql(DB,"SELECT amount::text FROM revenue_432.reviewed_reported_metrics ORDER BY period")
def stmt(prev,report,action="approve",period="2026-11-01",ref="f"):
    return ("INSERT INTO revenue_432.observation_review_event(previous_event_id,source,period,currency,metric,report_sha256,action,review_ref_sha256)"
            f" VALUES({prev if prev is not None else 'NULL'},'patreon','{period}','USD','gross_earnings','{h(report)}','{action}','{h(ref)}') RETURNING event_id;")
def main():
    global created
    prod=sql("revenue_432","SELECT count(*) FROM revenue_432.source_report")
    sql("postgres","CREATE DATABASE "+DB+" TEMPLATE template0 ALLOW_CONNECTIONS false;")
    created=True
    sql("postgres","REVOKE ALL ON DATABASE "+DB+" FROM PUBLIC; ALTER DATABASE "+DB+" ALLOW_CONNECTIONS true;")
    for f in ("001_evidence.sql","002_settlement.sql","003_exact_amount.sql"):
        sql(DB,file=ROOT/f)
    for c,amount in (("a","12.34"),("b","34.56"),("c","45.67")):
        sql(DB,f"INSERT INTO revenue_432.source_report(source,report_sha256,report_schema,warning_count,source_hashes) VALUES('patreon','{h(c)}','432-revenue-observations/1',0,'{{}}'); INSERT INTO revenue_432.reported_observation(source,report_sha256,period,currency,metric,amount,calendar) VALUES('patreon','{h(c)}','2026-11-01','USD','gross_earnings',{amount},'America/Los_Angeles');")
    sql(DB,f"INSERT INTO revenue_432.reported_observation(source,report_sha256,period,currency,metric,amount,calendar) VALUES('patreon','{h('a')}','2026-12-01','USD','gross_earnings',1.23,'America/Los_Angeles');")
    sql(DB,f"INSERT INTO revenue_432.reviewed_observation(source,period,currency,metric,report_sha256,review_reference) VALUES('patreon','2026-11-01','USD','gross_earnings','{h('a')}','synthetic');")
    check("legacy_nonempty_guard",sql(DB,file=ROOT/"004_observation_review_history.sql",expect_error=True))
    check("failed_migration_atomic",sql(DB,"SELECT to_regclass('revenue_432.observation_review_event') IS NULL;")=="t")
    sql(DB,"DELETE FROM revenue_432.reviewed_observation;")
    sql(DB,file=ROOT/"004_observation_review_history.sql")
    check("empty_review_view",view()=="")
    check("first_revoke_rejected",sql(DB,stmt(None,"a","revoke"),expect_error=True))
    a=sql(DB,stmt(None,"a"))
    check("first_approval",count()=="1" and view()=="12.34")
    check("duplicate_root_rejected",sql(DB,stmt(None,"b"),expect_error=True))
    check("repeated_approval_rejected",sql(DB,stmt(a,"a"),expect_error=True))
    check("wrong_revoke_report_rejected",sql(DB,stmt(a,"b","revoke"),expect_error=True))
    b=sql(DB,stmt(a,"b"))
    check("supersession_preserves_history",count()=="2" and view()=="34.56")
    check("branch_rejected",sql(DB,stmt(a,"c"),expect_error=True))
    check("cross_stream_predecessor_rejected",sql(DB,stmt(b,"a",period="2026-12-01"),expect_error=True))
    check("missing_observation_rejected",sql(DB,stmt(b,"d"),expect_error=True))
    c=sql(DB,stmt(b,"b","revoke"))
    check("revocation_removes_current_view",count()=="3" and view()=="")
    check("repeated_revoke_rejected",sql(DB,stmt(c,"b","revoke"),expect_error=True))
    d=sql(DB,stmt(c,"a"))
    check("reapproval_after_revoke",count()=="4" and view()=="12.34")
    check("update_blocked",sql(DB,"UPDATE revenue_432.observation_review_event SET action='revoke';",expect_error=True))
    check("delete_blocked",sql(DB,"DELETE FROM revenue_432.observation_review_event;",expect_error=True))
    check("truncate_blocked",sql(DB,"TRUNCATE revenue_432.observation_review_event;",expect_error=True))
    check("legacy_insert_blocked",sql(DB,f"INSERT INTO revenue_432.reviewed_observation(source,period,currency,metric,report_sha256,review_reference) VALUES('patreon','2026-11-01','USD','gross_earnings','{h('a')}','synthetic');",expect_error=True))
    def attempt(report):
        return sql(DB,stmt(d,report),expect_error=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        failures=list(pool.map(attempt,["b","c"]))
    check("concurrent_competing_children",sorted(failures)==[False,True] and count()=="5" and view() in ("34.56","45.67"))
    check("separate_stream_approval",bool(sql(DB,stmt(None,"a",period="2026-12-01"))) and count()=="6" and len(view().splitlines())==2)
    check("public_table_privileges_absent",sql(DB,"SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a WHERE n.nspname='revenue_432' AND c.relname='observation_review_event' AND a.grantee=0;")=="0")
    check("production_unchanged",sql("revenue_432","SELECT count(*) FROM revenue_432.source_report")==prod)
try:
    main()
finally:
    if created: sql("postgres","DROP DATABASE "+DB+";")
    check("temporary_db_removed",sql("postgres","SELECT count(*) FROM pg_database WHERE datname='"+DB+"';")=="0")
    print(json.dumps({"checks":checks,"passed":sum(checks.values()),"total":len(checks),"synthetic_only":True},sort_keys=True))
