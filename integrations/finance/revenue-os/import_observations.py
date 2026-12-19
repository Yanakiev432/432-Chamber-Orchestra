"""Atomic import of sanitized preflight v1.3, never a bank settlement or public figure.

Default is a local plan. Writes require an explicit expected preflight SHA and
approved currency list. Live application is disabled until account provenance
and separate import role gates are approved. QA uses a disposable dedicated DB.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from observations import normalize, Invalid, SHA, MONTH, CUR, MONEY, valid

MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 100_000
QA_DB = re.compile(r"revenue_432_import_qa_[a-f0-9]{12}")
METRICS = {
    "patreon": ("America/Los_Angeles", {"gross_earnings", "reported_net_earnings", "finalized_earnings", "withdrawals_gross", "payout_fees", "reported_payout_sent"}),
    "bandcamp": ("UTC", {"gross_digital_sales_ex_tax", "reported_sale_net_partial", "reported_payout_received"}),
}
class ImportRejected(ValueError):
    pass

def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ImportRejected("DUPLICATE_JSON_KEY")
        out[k] = v
    return out

def reject_constant(_):
    raise ImportRejected("NONFINITE_JSON")

def prepare(path, currencies):
    with Path(path).open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise ImportRejected("REPORT_SIZE")
    try:
        doc = json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
        report = normalize(doc, hashlib.sha256(raw).hexdigest())
    except (Invalid, ValueError, TypeError, RecursionError, UnicodeError) as e:
        if isinstance(e, ImportRejected):
            raise
        raise ImportRejected("PREFLIGHT_INVALID") from None
    return validate(report, currencies)

def validate(report, currencies):
    if not currencies or any(not valid(CUR, c) for c in currencies):
        raise ImportRejected("CURRENCY_POLICY_REQUIRED")
    if not isinstance(report, dict) or set(report) != {
        "schema","source","report_sha256","source_hashes","warning_count",
        "observations","accounting_ready","public_release_approved"
    }:
        raise ImportRejected("REPORT_SCHEMA")
    source = report["source"]
    if (not isinstance(source, str) or source not in METRICS or
        report["schema"] != "432-revenue-observations/1" or not valid(SHA, report["report_sha256"]) or
        report["accounting_ready"] is not False or report["public_release_approved"] is not False):
        raise ImportRejected("REPORT_STATUS")
    hashes = report["source_hashes"]
    required = {"payouts","earnings","transactions"} if source == "patreon" else {"raw"}
    if not isinstance(hashes, dict) or set(hashes) != required or any(not valid(SHA,v) for v in hashes.values()):
        raise ImportRejected("PROVENANCE")
    n = report["warning_count"]
    if type(n) is not int or not 0 <= n <= 2147483647:
        raise ImportRejected("WARNINGS")
    rows = report["observations"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ImportRejected("ROW_COUNT")
    calendar, metrics = METRICS[source]
    seen = set()
    for r in rows:
        if not isinstance(r, dict) or set(r) != {"period","currency","metric","amount","calendar","status","bank_settlement_verified"}:
            raise ImportRejected("ROW_SCHEMA")
        if (not valid(MONTH,r["period"]) or r["period"][:4] == "0000" or
            not valid(CUR,r["currency"]) or r["currency"] not in currencies or
            not isinstance(r["metric"],str) or r["metric"] not in metrics or
            not valid(MONEY,r["amount"]) or r["calendar"] != calendar or
            r["status"] != "reported_unverified" or r["bank_settlement_verified"] is not False):
            raise ImportRejected("ROW_INVALID_OR_CURRENCY_NOT_APPROVED")
        identity = (r["period"],r["currency"],r["metric"])
        if identity in seen:
            raise ImportRejected("DUPLICATE_ROW")
        seen.add(identity)
    return report

SQL = """
BEGIN ISOLATION LEVEL READ COMMITTED;
SET LOCAL search_path=pg_catalog,pg_temp;
SET LOCAL lock_timeout='5s';
SET LOCAL statement_timeout='30s';
DO $guard$
BEGIN
 IF current_database() !~ '^revenue_432_import_qa_[a-f0-9]{12}$' THEN
   RAISE EXCEPTION 'IMPORT_DATABASE_DENIED';
 END IF;
 IF (SELECT count(*) FROM pg_constraint WHERE connamespace='revenue_432'::regnamespace
     AND conname IN ('reported_amount_exact','payout_amount_exact','receipt_amount_exact','match_amount_exact') AND convalidated) <> 4 THEN
   RAISE EXCEPTION 'IMPORT_MIGRATION_REQUIRED';
 END IF;
END $guard$;
CREATE TEMP TABLE import_meta ON COMMIT DROP AS
SELECT d->>'source' AS source,d->>'report_sha256' AS report_sha256,
       d->>'schema' AS report_schema,(d->>'warning_count')::integer AS warning_count,
       d->'source_hashes' AS source_hashes,d->'observations' AS observations
FROM (SELECT convert_from(decode('__PAYLOAD__','base64'),'UTF8')::jsonb AS d) p;
CREATE TEMP TABLE import_rows ON COMMIT DROP AS
SELECT m.source,m.report_sha256,(r.period||'-01')::date AS period,r.currency,r.metric,
       r.amount::numeric AS amount,r.calendar
FROM import_meta m CROSS JOIN LATERAL jsonb_to_recordset(m.observations)
 AS r(period text,currency text,metric text,amount text,calendar text);
CREATE TEMP TABLE import_result (result text, n bigint);
DO $import$
DECLARE m record; stored record; inserted_count bigint; n bigint;
BEGIN
 SELECT * INTO STRICT m FROM import_meta;
 SELECT count(*) INTO n FROM import_rows;
 INSERT INTO revenue_432.source_report(source,report_sha256,report_schema,warning_count,source_hashes)
 VALUES(m.source,m.report_sha256,m.report_schema,m.warning_count,m.source_hashes)
 ON CONFLICT (source,report_sha256) DO NOTHING;
 GET DIAGNOSTICS inserted_count = ROW_COUNT;
 IF inserted_count = 0 THEN
   SELECT * INTO STRICT stored FROM revenue_432.source_report s
   WHERE s.source=m.source AND s.report_sha256=m.report_sha256;
   IF (stored.report_schema,stored.warning_count,stored.source_hashes)
      IS DISTINCT FROM (m.report_schema,m.warning_count,m.source_hashes)
      OR EXISTS (
       SELECT period,currency,metric,amount,calendar FROM import_rows
       EXCEPT ALL
       SELECT period,currency,metric,amount,calendar FROM revenue_432.reported_observation o
       WHERE o.source=m.source AND o.report_sha256=m.report_sha256
      ) OR EXISTS (
       SELECT period,currency,metric,amount,calendar FROM revenue_432.reported_observation o
       WHERE o.source=m.source AND o.report_sha256=m.report_sha256
       EXCEPT ALL
       SELECT period,currency,metric,amount,calendar FROM import_rows
      ) THEN
       RAISE EXCEPTION 'IMPORT_CONFLICT';
   END IF;
   INSERT INTO import_result VALUES ('NOOP',n);
 ELSE
   INSERT INTO revenue_432.reported_observation(source,report_sha256,period,currency,metric,amount,calendar)
   SELECT source,report_sha256,period,currency,metric,amount,calendar FROM import_rows;
   INSERT INTO import_result VALUES ('CREATED',n);
 END IF;
END $import$;
COMMIT;
SELECT result||'|'||n FROM import_result;
"""

def qa_import(report, db, currencies, expected_sha):
    validate(report,currencies)
    if not valid(SHA,expected_sha) or expected_sha != report["report_sha256"]:
        raise ImportRejected("EXPECTED_HASH_MISMATCH")
    if not isinstance(db,str) or not QA_DB.fullmatch(db):
        raise ImportRejected("LIVE_IMPORT_NOT_ENABLED")
    payload = base64.b64encode(json.dumps(report,ensure_ascii=True,separators=(",",":"),allow_nan=False).encode()).decode("ascii")
    if not re.fullmatch(r"[A-Za-z0-9+/=]+",payload):
        raise ImportRejected("ENCODING_INVALID")
    # Connection fixed to local peer authentication, no inherited PG overrides.
    env = {k:v for k,v in os.environ.items() if not k.startswith("PG")}
    env["PGCONNECT_TIMEOUT"] = "5"
    try:
        p = subprocess.run(
            ["/usr/bin/psql","-X","-w","-qAt","-h","/var/run/postgresql","-p","5432","-d",db,"-v","ON_ERROR_STOP=1","-f","-"],
            input=SQL.replace("__PAYLOAD__",payload),text=True,encoding="utf-8",
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=60)
    except (OSError,subprocess.TimeoutExpired):
        raise ImportRejected("IMPORT_RESULT_UNKNOWN_RECONCILE") from None
    if p.returncode:
        # Never echo provider report contents, SQL payload or server diagnostics.
        code = "IMPORT_CONFLICT" if "IMPORT_CONFLICT" in p.stderr else "IMPORT_FAILED_OR_UNKNOWN"
        raise ImportRejected(code)
    m = re.fullmatch(r"(CREATED|NOOP)\|([0-9]+)",p.stdout.strip())
    if not m or int(m[2]) != len(report["observations"]):
        raise ImportRejected("IMPORT_RESULT_UNKNOWN_RECONCILE")
    return {"status":m[1],"rows":int(m[2]),"report_sha256":expected_sha,"bank_settlement_verified":False,"accounting_ready":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("preflight",type=Path)
    p.add_argument("--currency",action="append",required=True)
    p.add_argument("--qa-db")
    p.add_argument("--expected-sha")
    a=p.parse_args()
    try:
        currencies=frozenset(a.currency)
        r=prepare(a.preflight,currencies)
        if a.qa_db:
            result=qa_import(r,a.qa_db,currencies,a.expected_sha)
        else:
            result={"status":"PLAN_ONLY","source":r["source"],"report_sha256":r["report_sha256"],"rows":len(r["observations"]),"warning_count":r["warning_count"],"accounting_ready":False}
        print(json.dumps(result,sort_keys=True))
    except (OSError,ImportRejected) as e:
        code=str(e) if isinstance(e,ImportRejected) else "FILE_UNAVAILABLE"
        print(json.dumps({"status":"BLOCKED","reason":code}))
        raise SystemExit(1)

if __name__=="__main__":
    main()
