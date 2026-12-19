"""Exact admin script QA in isolated private PostgreSQL cluster; no live grants."""
import base64, json, os, pathlib, subprocess, tempfile
from import_observations import SQL
from observations import normalize
from test_observations import pat

ROOT=pathlib.Path(__file__).resolve().parent
BIN=pathlib.Path("/usr/lib/postgresql/18/bin")
checks={}
def check(name,value):
    checks[name]=bool(value)
    if not value: raise AssertionError(name)
def main():
    with tempfile.TemporaryDirectory(prefix="revenue-role-qa-") as directory:
        root=pathlib.Path(directory)
        data=root/"data"
        sock=root/"socket"
        sock.mkdir(mode=0o700)
        assert root.stat().st_mode&0o077==0
        env={k:v for k,v in os.environ.items() if not k.startswith("PG")}
        def run(args,stdin=None,expect_error=False):
            r=subprocess.run([str(x) for x in args],input=stdin,env=env,text=True,capture_output=True,timeout=60)
            if expect_error: return r.returncode!=0
            if r.returncode: raise RuntimeError(r.stderr[-900:])
            return r.stdout.strip()
        def q(db,sql=None,file=None,user="postgres",expect_error=False,stdin=None):
            args=[BIN/"psql","-X","-w","-qAt","-h",sock,"-p","55439","-U",user,"-d",db,"-v","ON_ERROR_STOP=1"]
            if file: args+=["-f",file]
            elif stdin is not None:args+=["-f","-"]
            else: args+=["-c",sql]
            return run(args,stdin,expect_error)
        started=False
        try:
            run([BIN/"initdb","-D",data,"-U","postgres","-A","trust","--no-sync","--locale=C"])
            run([BIN/"pg_ctl","-D",data,"-l",root/"postgres.log","-o",f"-p 55439 -h '' -k {sock} -c unix_socket_permissions=0700","-w","start"])
            started=True
            check("isolated_unix_socket_only",q("postgres","SHOW listen_addresses;")=="" and q("postgres","SHOW unix_socket_permissions;")=="0700")
            q("postgres","CREATE ROLE ivan LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;")
            q("postgres","CREATE DATABASE revenue_432 OWNER ivan TEMPLATE template0;")
            q("postgres","REVOKE ALL ON DATABASE revenue_432 FROM PUBLIC;")
            for f in ["001_evidence.sql","002_settlement.sql","003_exact_amount.sql","004_observation_review_history.sql","005_settlement_review_history.sql"]:
                q("revenue_432",file=ROOT/f,user="ivan")
            check("admin_wrong_database_refused",q("postgres",file=ROOT/"admin_create_role_groups.sql",expect_error=True))
            check("exact_admin_script",q("revenue_432",file=ROOT/"admin_create_role_groups.sql")=="REVENUE_432_ROLE_GROUPS_CREATED")
            check("repeat_admin_script_refused",q("revenue_432",file=ROOT/"admin_create_role_groups.sql",expect_error=True))
            check("four_nologin_groups",q("revenue_432","SELECT count(*) FROM pg_roles WHERE rolname IN ('revenue_432_import','revenue_432_evidence','revenue_432_review','revenue_432_read') AND NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolreplication AND NOT rolbypassrls;")=="4")
            check("no_memberships",q("revenue_432","SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.roleid WHERE r.rolname IN ('revenue_432_import','revenue_432_evidence','revenue_432_review','revenue_432_read');")=="0")
            # Clone only inside this private cluster for the exact import SQL guard.
            qa="revenue_432_import_qa_123456abcdef"
            q("postgres","CREATE DATABASE "+qa+" OWNER ivan TEMPLATE revenue_432;")
            q("postgres","REVOKE ALL ON DATABASE "+qa+" FROM PUBLIC; GRANT CONNECT,TEMP ON DATABASE "+qa+" TO revenue_432_import;")
            report=normalize(pat(),"a"*64)
            payload=base64.b64encode(json.dumps(report,separators=(",",":")).encode()).decode()
            inp="SET ROLE revenue_432_import;\n"+SQL.replace("__PAYLOAD__",payload)
            check("exact_import_sql_under_restricted_role",q(qa,stdin=inp)=="CREATED|6")
            check("exact_import_noop_under_restricted_role",q(qa,stdin=inp)=="NOOP|6")
            def asrole(role,sql,deny=False):return q(qa,"SET ROLE "+role+"; "+sql,expect_error=deny)
            check("import_cannot_update",asrole("revenue_432_import","UPDATE revenue_432.source_report SET warning_count=0;",True))
            check("import_cannot_delete",asrole("revenue_432_import","DELETE FROM revenue_432.reported_observation;",True))
            check("import_cannot_review",asrole("revenue_432_import","SELECT * FROM revenue_432.observation_review_event;",True))
            check("import_cannot_settlement",asrole("revenue_432_import","SELECT * FROM revenue_432.settlement_evidence;",True))
            check("import_cannot_ddl",asrole("revenue_432_import","CREATE TABLE revenue_432.nope(i int);",True))
            check("reader_can_read_views",asrole("revenue_432_read","SELECT count(*) FROM revenue_432.reviewed_reported_metrics;")=="0")
            check("reader_cannot_read_raw",asrole("revenue_432_read","SELECT * FROM revenue_432.source_report;",True))
            check("reader_cannot_insert",asrole("revenue_432_read","INSERT INTO revenue_432.source_report DEFAULT VALUES;",True))
            check("evidence_can_insert",asrole("revenue_432_evidence","INSERT INTO revenue_432.settlement_evidence(evidence_sha256,evidence_kind,review_ref_sha256) VALUES('"+("b"*64)+"','bank_statement','"+("c"*64)+"') RETURNING evidence_kind;")=="bank_statement")
            check("evidence_cannot_import",asrole("revenue_432_evidence","SELECT * FROM revenue_432.source_report;",True))
            check("review_cannot_update",asrole("revenue_432_review","UPDATE revenue_432.reported_observation SET amount=0;",True))
            check("review_cannot_import",asrole("revenue_432_review","INSERT INTO revenue_432.source_report DEFAULT VALUES;",True))
            stmt=("INSERT INTO revenue_432.observation_review_event(source,period,currency,metric,report_sha256,action,review_ref_sha256) VALUES('patreon','2026-11-01','USD','gross_earnings','"+("a"*64)+"','approve','"+("d"*64)+"') RETURNING event_id;")
            check("review_can_append",asrole("revenue_432_review",stmt)=="1")
            check("reader_sees_approval",asrole("revenue_432_read","SELECT count(*) FROM revenue_432.reviewed_reported_metrics;")=="1")
            check("review_cannot_delete_history",asrole("revenue_432_review","DELETE FROM revenue_432.observation_review_event;",True))
            check("review_cannot_override_identity",asrole("revenue_432_review","INSERT INTO revenue_432.observation_review_event(event_id) OVERRIDING SYSTEM VALUE VALUES(999);",True))
            check("review_cannot_override_timestamp",asrole("revenue_432_review","INSERT INTO revenue_432.observation_review_event(reviewed_at) VALUES(now());",True))
        finally:
            if started:run([BIN/"pg_ctl","-D",data,"-m","fast","-w","stop"])
    check("private_cluster_removed",not root.exists())
try:main()
finally:print(json.dumps({"checks":checks,"passed":sum(checks.values()),"total":len(checks),"isolated_cluster":True,"production_roles_created":False},sort_keys=True))
