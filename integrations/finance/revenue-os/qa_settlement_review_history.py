"""Disposable PostgreSQL integration QA; no real source or settlement data."""
import concurrent.futures
import json
import pathlib
import secrets
import subprocess
ROOT=pathlib.Path(__file__).resolve().parent
DB="revenue_432_settlement_qa_"+secrets.token_hex(6)
checks={}
created=False
def sql(db,statement=None,file=None,expect_error=False):
    a=["psql","-X","-w","-qAt","-h","/var/run/postgresql","-d",db,"-v","ON_ERROR_STOP=1"]
    a+=["-f",str(file)] if file else ["-c",statement]
    r=subprocess.run(a,text=True,capture_output=True,timeout=30)
    if expect_error:return r.returncode!=0
    if r.returncode:raise RuntimeError(r.stderr[:500])
    return r.stdout.strip()
def check(name,value):
    checks[name]=bool(value)
    if not value:raise AssertionError(name)
def h(c):return c*64
def count():return sql(DB,"SELECT count(*) FROM revenue_432.settlement_review_event")
def view():return sql(DB,"SELECT rail,matched_receipts,matched_amount,evidence_state FROM revenue_432.reviewed_settlement_monthly ORDER BY rail")
def stmt(p,r,prevp=None,prevr=None,action="approve",rail="bank",currency="USD",amount="12.34"):
    return ("INSERT INTO revenue_432.settlement_review_event(previous_payout_event_id,previous_receipt_event_id,source,payout_ref_sha256,rail,receipt_ref_sha256,currency,amount,action,review_ref_sha256)"
       f" VALUES({prevp if prevp is not None else 'NULL'},{prevr if prevr is not None else 'NULL'},'patreon','{h(p)}','{rail}','{h(r)}','{currency}',{amount},'{action}','{h('f')}') RETURNING event_id;")
def main():
    global created
    prod=sql("revenue_432","SELECT count(*) FROM revenue_432.settlement_match;")
    sql("postgres","CREATE DATABASE "+DB+" TEMPLATE template0 ALLOW_CONNECTIONS false;");created=True
    sql("postgres","REVOKE ALL ON DATABASE "+DB+" FROM PUBLIC; ALTER DATABASE "+DB+" ALLOW_CONNECTIONS true;")
    for f in ("001_evidence.sql","002_settlement.sql","003_exact_amount.sql","004_observation_review_history.sql"):
        sql(DB,file=ROOT/f)
    for c,kind in [("a","patreon_payout_statement"),("b","bank_statement"),("c","paypal_statement")]:
        sql(DB,f"INSERT INTO revenue_432.settlement_evidence(evidence_sha256,evidence_kind,review_ref_sha256) VALUES('{h(c)}','{kind}','{h('f')}');")
    for p in "123":
        sql(DB,f"INSERT INTO revenue_432.payout_claim(source,payout_ref_sha256,sent_date,currency,amount,evidence_sha256,evidence_kind) VALUES('patreon','{h(p)}','2026-11-15','USD',12.34,'{h('a')}','patreon_payout_statement');")
    for r,rail,curr,amount,ev,kind in [
        ("4","bank","USD","12.34","b","bank_statement"),("5","paypal","USD","12.34","c","paypal_statement"),
        ("6","bank","USD","13.00","b","bank_statement"),("7","bank","EUR","12.34","b","bank_statement"),
        ("8","bank","USD","12.34","b","bank_statement"),("9","bank","USD","12.34","b","bank_statement")]:
        sql(DB,f"INSERT INTO revenue_432.receipt_observation(rail,receipt_ref_sha256,credited_date,currency,amount,evidence_sha256,evidence_kind) VALUES('{rail}','{h(r)}','2026-11-16','{curr}',{amount},'{h(ev)}','{kind}');")
    legacy=f"INSERT INTO revenue_432.settlement_match(source,payout_ref_sha256,rail,receipt_ref_sha256,currency,amount,review_ref_sha256) VALUES('patreon','{h('1')}','bank','{h('4')}','USD',12.34,'{h('f')}');"
    sql(DB,legacy)
    check("legacy_nonempty_guard",sql(DB,file=ROOT/"005_settlement_review_history.sql",expect_error=True))
    check("failed_migration_atomic",sql(DB,"SELECT to_regclass('revenue_432.settlement_review_event') IS NULL;")=="t")
    sql(DB,"DELETE FROM revenue_432.settlement_match;")
    sql(DB,file=ROOT/"005_settlement_review_history.sql")
    check("empty_review_view",view()=="")
    check("initial_revoke_rejected",sql(DB,stmt("1","4",action="revoke"),expect_error=True))
    check("different_amount_rejected",sql(DB,stmt("1","6"),expect_error=True))
    check("different_currency_rejected",sql(DB,stmt("1","7"),expect_error=True))
    check("overprecision_rejected",sql(DB,stmt("1","4",amount="12.340"),expect_error=True))
    a=sql(DB,stmt("1","4"))
    check("bank_approval",count()=="1" and view()=="bank|1|12.34|reviewed_bank_statement_match")
    check("duplicate_payout_root_rejected",sql(DB,stmt("1","8"),expect_error=True))
    check("duplicate_receipt_root_rejected",sql(DB,stmt("2","4"),expect_error=True))
    check("active_payout_reassignment_rejected",sql(DB,stmt("1","8",prevp=a),expect_error=True))
    check("active_receipt_reassignment_rejected",sql(DB,stmt("2","4",prevr=a),expect_error=True))
    check("wrong_pair_revocation_rejected",sql(DB,stmt("1","8",prevp=a,prevr=a,action="revoke"),expect_error=True))
    check("one_sided_revocation_rejected",sql(DB,stmt("1","4",prevp=a,action="revoke"),expect_error=True))
    b=sql(DB,stmt("1","4",prevp=a,prevr=a,action="revoke"))
    check("revocation_removes_match",count()=="2" and view()=="")
    check("repeated_revocation_rejected",sql(DB,stmt("1","4",prevp=b,prevr=b,action="revoke"),expect_error=True))
    c=sql(DB,stmt("1","5",prevp=b,rail="paypal"))
    check("released_payout_reassigned",count()=="3" and view()=="paypal|1|12.34|reviewed_paypal_statement_match_not_bank")
    d=sql(DB,stmt("2","4",prevr=b))
    check("released_receipt_reassigned",count()=="4" and len(view().splitlines())==2)
    check("bank_paypal_not_combined","bank|1|12.34|reviewed_bank_statement_match" in view() and "paypal|1|12.34|reviewed_paypal_statement_match_not_bank" in view())
    check("old_branch_rejected",sql(DB,stmt("1","9",prevp=b),expect_error=True))
    e=sql(DB,stmt("1","5",prevp=c,prevr=c,rail="paypal",action="revoke"))
    check("paypal_revoked",count()=="5" and view()=="bank|1|12.34|reviewed_bank_statement_match")
    def attempt(p):
        return sql(DB,stmt(p,"8",prevp=e if p=="1" else None),expect_error=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        failures=list(pool.map(attempt,["1","3"]))
    check("concurrent_receipt_claim_one_winner",sorted(failures)==[False,True] and count()=="6")
    check("current_bank_sum",view()=="bank|2|24.68|reviewed_bank_statement_match")
    check("update_blocked",sql(DB,"UPDATE revenue_432.settlement_review_event SET action='revoke';",expect_error=True))
    check("delete_blocked",sql(DB,"DELETE FROM revenue_432.settlement_review_event;",expect_error=True))
    check("truncate_blocked",sql(DB,"TRUNCATE revenue_432.settlement_review_event;",expect_error=True))
    check("legacy_insert_blocked",sql(DB,legacy,expect_error=True))
    check("public_table_privileges_absent",sql(DB,"SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a WHERE n.nspname='revenue_432' AND c.relname='settlement_review_event' AND a.grantee=0;")=="0")
    check("production_unchanged",sql("revenue_432","SELECT count(*) FROM revenue_432.settlement_match;")==prod)
try:main()
finally:
    if created:sql("postgres","DROP DATABASE "+DB+";")
    check("temporary_db_removed",sql("postgres","SELECT count(*) FROM pg_database WHERE datname='"+DB+"';")=="0")
    print(json.dumps({"checks":checks,"passed":sum(checks.values()),"total":len(checks),"synthetic_only":True},sort_keys=True))
