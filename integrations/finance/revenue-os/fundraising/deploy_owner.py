"""Native owner/DBA deployment of a pinned GFI archive; never an RA execution adapter."""
import argparse,hashlib,json,re,subprocess,sys,os
from pathlib import Path
from postgres_runtime import VIEWS
TABLES=frozenset("snapshot entity observation legacy_rank international_detail source_link donor_signal programme funding_evidence opportunity identity_link financial_fact gleif_bg_batch gleif_bg_page identity_candidate irs_bmf_candidate gleif_relationship funding_peer funding_peer_alias grant_observation grant_screening nccs_paid_grant nccs_import_receipt ce_project ce_participant ce_receipt music_support_observation music_archive_receipt funding_route_review proposal_source_review proposal_route_basis applicant_public_evidence".split())
DB="gfi432"
OWNER="gfi432_owner"
READER="gfi432_reader"
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def bundle(archive,manifest):
    b=manifest["deployment_bundle"];counts=manifest["table_counts"];digests=manifest["table_digests_sha256"]
    if manifest.get("status")!="PASS" or manifest.get("production_changed") is not False or not manifest.get("scratch_removed",False):raise ValueError("UNACCEPTED_STAGING")
    if set(counts)!=TABLES or set(digests)!=TABLES or any(type(n) is not int or n<0 for n in counts.values()) or any(not re.fullmatch(r"[a-f0-9]{64}",h) for h in digests.values()):raise ValueError("TABLE_CONTRACT")
    if b.get("scope")!="private_gfi_432_schema_only" or b.get("live_restore_authorized") is not False or not re.fullmatch(r"[a-f0-9]{64}",b["sha256"]):raise ValueError("BUNDLE_CONTRACT")
    if Path(archive).stat().st_size!=b["bytes"] or sha(archive)!=b["sha256"]:raise ValueError("ARCHIVE_HASH")
    return b["sha256"]
def preflight(sql):
    q="""SELECT json_build_object('server',current_setting('server_version_num')::int,
    'admin',(SELECT rolsuper FROM pg_roles WHERE rolname=current_user),
    'local',inet_server_addr() IS NULL OR inet_server_addr() <<= inet '127.0.0.0/8' OR inet_server_addr()=inet '::1',
    'database',current_database(),'target_exists',EXISTS(SELECT 1 FROM pg_database WHERE datname='gfi432'),
    'roles_exist',EXISTS(SELECT 1 FROM pg_roles WHERE rolname IN ('gfi432_owner','gfi432_reader')));"""
    r=json.loads(sql("postgres",q))
    if not (180000<=r["server"]<=189999 and r["admin"] is True and r["local"] is True and r["database"]=="postgres"):raise ValueError("LOCAL_PG18_DBA_REQUIRED")
    if r["target_exists"] or r["roles_exist"]:raise ValueError("TARGET_OR_ROLE_EXISTS_STOP")
    return r
def digest_query(t):
    if t not in TABLES:raise ValueError("TABLE")
    return """SET TIME ZONE 'UTC'; SET DateStyle TO ISO, YMD;
SELECT encode(sha256(convert_to(coalesce(string_agg(h,'' ORDER BY h COLLATE "C"),''),'UTF8')),'hex') FROM (SELECT encode(sha256(convert_to(to_jsonb(x)::text,'UTF8')),'hex') h FROM gfi_432."""+t+" x) q;"
def verify_tables(sql,manifest):
    present=set(sql(DB,"SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='gfi_432' AND c.relkind IN ('r','p') ORDER BY relname;").splitlines())
    if present!=TABLES:raise ValueError("TABLE_INVENTORY")
    for t in sorted(TABLES):
        if sql(DB,"SELECT count(*) FROM gfi_432."+t+";")!=str(manifest["table_counts"][t]):raise ValueError("COUNT_"+t)
        if sql(DB,digest_query(t))!=manifest["table_digests_sha256"][t]:raise ValueError("DIGEST_"+t)
    return len(present)
def verify_reader(sql):
    q="""SELECT (SELECT NOT(rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls) AND rolcanlogin AND NOT rolinherit FROM pg_roles WHERE rolname='gfi432_reader')
    AND (SELECT NOT rolcanlogin AND NOT(rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls) FROM pg_roles WHERE rolname='gfi432_owner')
    AND NOT EXISTS(SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname='gfi432_reader'))
    AND (SELECT pg_get_userbyid(datdba)='gfi432_owner' FROM pg_database WHERE datname='gfi432')
    AND has_database_privilege('gfi432_reader','gfi432','CONNECT')
    AND NOT has_database_privilege('gfi432_reader','gfi432','CREATE,TEMPORARY')
    AND has_schema_privilege('gfi432_reader','gfi_432','USAGE')
    AND NOT has_schema_privilege('gfi432_reader','gfi_432','CREATE')
    AND NOT has_schema_privilege('gfi432_reader','public','CREATE')
    AND NOT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='gfi_432' AND c.relkind IN ('r','p') AND has_table_privilege('gfi432_reader',c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER'));"""
    if sql(DB,q)!="t":raise ValueError("READER_PRIVILEGES")
    for v in VIEWS:
        if sql(DB,"SELECT has_table_privilege('gfi432_reader','gfi_432."+v+"','SELECT') AND NOT has_table_privilege('gfi432_reader','gfi_432."+v+"','INSERT,UPDATE,DELETE');")!="t":raise ValueError("VIEW_"+v)
def install(sql,restore,archive,manifest):
    d=bundle(archive,manifest);preflight(sql)
    # No destructive commands. Existing role or database always stops. Failed candidate stays isolated for DBA review.
    sql("postgres","BEGIN; CREATE ROLE gfi432_owner NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS; CREATE ROLE gfi432_reader LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS; COMMIT;")
    sql("postgres","CREATE DATABASE gfi432 OWNER gfi432_owner TEMPLATE template0 ENCODING 'UTF8';")
    sql("postgres","REVOKE ALL ON DATABASE gfi432 FROM PUBLIC;")
    sql(DB,"REVOKE ALL ON SCHEMA public FROM PUBLIC;")
    restore(archive)
    n=verify_tables(sql,manifest)
    sql(DB,"SET ROLE gfi432_owner; REVOKE ALL ON SCHEMA gfi_432 FROM PUBLIC; REVOKE ALL ON ALL TABLES IN SCHEMA gfi_432 FROM PUBLIC; GRANT USAGE ON SCHEMA gfi_432 TO gfi432_reader; GRANT SELECT ON "+",".join("gfi_432."+v for v in VIEWS)+" TO gfi432_reader; RESET ROLE;")
    sql("postgres","GRANT CONNECT ON DATABASE gfi432 TO gfi432_reader;")
    verify_reader(sql)
    return {"status":"DATABASE_CANDIDATE_VERIFIED","archive_sha256":d,"tables_exact":n,"reader_role_grants_verified":True,"reader_login_provisioned":False,"live_application_activated":False}
def native():
    if not sys.platform.startswith("linux") or not sys.stdin.isatty() or not sys.stdout.isatty():raise SystemExit("NATIVE_INTERACTIVE_LINUX_DBA_SESSION_REQUIRED")
    bin=Path("/usr/lib/postgresql/18/bin")
    env={k:v for k,v in os.environ.items() if not k.startswith("PG")}
    prefix=["sudo","-n","-u","postgres","--"]
    conn=["-h","/var/run/postgresql","-p","5432","-U","postgres","-w"]
    def sql(db,q):
        r=subprocess.run(prefix+[str(bin/"psql"),*conn,"-X","-qAt","-v","ON_ERROR_STOP=1","-d",db],input=q.encode(),capture_output=True,env=env,timeout=60)
        if r.returncode:raise ValueError("DB_COMMAND_FAILED")
        return r.stdout.decode("utf-8").strip()
    def restore(archive):
        with Path(archive).open("rb") as f:
            r=subprocess.run(prefix+[str(bin/"pg_restore"),*conn,"--dbname=gfi432","--role=gfi432_owner","--no-owner","--no-acl","--single-transaction","--exit-on-error"],stdin=f,capture_output=True,env=env,timeout=180)
        if r.returncode:raise ValueError("RESTORE_FAILED")
    return sql,restore
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--archive",required=True,type=Path);p.add_argument("--manifest",required=True,type=Path);p.add_argument("--apply",action="store_true");a=p.parse_args()
    m=json.loads(a.manifest.read_text(encoding="utf-8"));d=bundle(a.archive,m);sql,restore=native();print(json.dumps(preflight(sql),indent=2));print("Archive SHA256:",d)
    if not a.apply:return
    if input("Type DEPLOY "+d+" to create only the new gfi432 database and two dedicated roles: ")!="DEPLOY "+d:raise SystemExit("NOT_APPROVED")
    print(json.dumps(install(sql,restore,a.archive,m),indent=2))
if __name__=="__main__":main()
