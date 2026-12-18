"""Isolated PostgreSQL 18 QA of the local GFI projection. Never uses existing DB services."""
import csv,hashlib,json,os,re,secrets,shutil,socket,sqlite3,subprocess,tempfile
from pathlib import Path
from contextlib import closing
from decimal import Decimal
ROOT=Path(__file__).resolve().parent
BIN=Path(r'C:\Program Files\PostgreSQL\18\bin')
TABLES=('snapshot','entity','observation','legacy_rank','international_detail','source_link','donor_signal','programme','funding_evidence','opportunity','gleif_bg_batch','gleif_bg_page','identity_candidate','irs_bmf_candidate','gleif_relationship','funding_peer','funding_peer_alias','grant_observation','grant_screening','nccs_paid_grant','nccs_import_receipt','ce_project','ce_participant','ce_receipt','music_support_observation','music_archive_receipt','funding_route_review','proposal_source_review','proposal_route_basis','applicant_public_evidence')
NULL='__432_GFI_NULL_9db02b9a__'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(export_bundle=False):
    source=ROOT/'state/gfi.sqlite3';before=sha(source)
    scratch=Path(tempfile.mkdtemp(prefix='432-gfi-pg18-'));data=scratch/'data';pwfile=scratch/'init.pw';log=scratch/'postgres.log'
    passwords={k:secrets.token_hex(24) for k in ('qa_bootstrap','qa_owner','qa_reader')}
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    started=False;checks=[]
    def check(name,ok):
        if not ok:raise RuntimeError('GATE_'+name)
        checks.append(name);print(name,'PASS',flush=True)
    def cli(cmd,args,*,user=None,stdin=None,fail=False):
        env=os.environ.copy()
        for k in tuple(env):
            if k.startswith('PG'):env.pop(k)
        env.update(PGCLIENTENCODING='UTF8',PGCONNECT_TIMEOUT='4')
        if user:env['PGPASSWORD']=passwords[user]
        silent=(cmd=='pg_ctl')
        p=subprocess.run([str(BIN/(cmd+'.exe')),*map(str,args)],input=stdin,stdout=subprocess.DEVNULL if silent else subprocess.PIPE,stderr=subprocess.DEVNULL if silent else subprocess.PIPE,env=env,timeout=30 if silent else 45)
        if fail:return p.returncode!=0
        if p.returncode:raise RuntimeError(cmd+'_FAILED_'+str(p.returncode))
        return (p.stdout or b'').decode('utf-8',errors='replace').strip()
    def sql(user,db,s,fail=False):
        return cli('psql',['-X','-qAt','-v','ON_ERROR_STOP=1','-h','127.0.0.1','-p',port,'-U',user,'-d',db],user=user,stdin=s.encode(),fail=fail)
    def dbargs(user,db):return ['-h','127.0.0.1','-p',port,'-U',user,'-d',db]
    try:
        version=cli('postgres',['--version']);check('postgresql_18','(PostgreSQL) 18.' in version)
        pwfile.write_text(passwords['qa_bootstrap']+'\n',encoding='ascii')
        cli('initdb',['-D',data,'-U','qa_bootstrap','--pwfile='+str(pwfile),'--auth-host=scram-sha-256','--auth-local=scram-sha-256','--encoding=UTF8','--locale=C','--no-instructions','--no-sync'])
        pwfile.unlink()
        cli('pg_ctl',['-D',data,'-l',log,'-o','-h 127.0.0.1 -p '+str(port),'-w','-t','20','start']);started=True
        check('loopback_only',sql('qa_bootstrap','postgres','SHOW listen_addresses;')=='127.0.0.1')
        for u in ('qa_owner','qa_reader'):
            sql('qa_bootstrap','postgres',"CREATE ROLE "+u+" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '"+passwords[u]+"';")
        sql('qa_bootstrap','postgres','CREATE DATABASE qa_gfi OWNER qa_owner;')
        sql('qa_bootstrap','postgres','REVOKE ALL ON DATABASE qa_gfi FROM PUBLIC; GRANT CONNECT ON DATABASE qa_gfi TO qa_reader;')
        check('owner_not_superuser',sql('qa_owner','qa_gfi','SELECT NOT rolsuper FROM pg_roles WHERE rolname=current_user;')=='t')
        schema=(ROOT/'postgres.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_002_sources.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_003_funding.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_004_nccs.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_005_creative_europe.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_006_music.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_007_proposal.sql').read_text(encoding='utf-8')+'\n'+(ROOT/'postgres_008_applicant.sql').read_text(encoding='utf-8')
        sql('qa_owner','qa_gfi',schema);sql('qa_owner','qa_gfi',schema)
        check('migration_replay',sql('qa_owner','qa_gfi',"SELECT count(*) FROM information_schema.tables WHERE table_schema='gfi_432' AND table_type='BASE TABLE';")=='32')
        counts={};copy_cmds=['BEGIN;']
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('PRAGMA query_only=ON')
            for table in TABLES:
                cols=[r[1] for r in c.execute('PRAGMA table_info('+table+')')]
                assert all(re.fullmatch(r'[a-z_][a-z0-9_]*',x) for x in cols)
                csvpath=scratch/(table+'.csv')
                counts[table]=0
                with csvpath.open('w',encoding='utf-8',newline='') as f:
                    writer=csv.writer(f)
                    for row in c.execute('SELECT * FROM '+table):
                        if any(v==NULL for v in row):raise ValueError('NULL_COLLISION')
                        writer.writerow([NULL if v is None else v for v in row]);counts[table]+=1
                path=csvpath.as_posix();assert "'" not in path
                copy_cmds.append("\\copy gfi_432."+table+"("+','.join(cols)+") FROM '"+path+"' WITH (FORMAT csv, NULL '"+NULL+"', ENCODING 'UTF8')")
            keys='\n'.join('|'.join(r) for r in c.execute('SELECT jurisdiction,scheme,identifier FROM entity ORDER BY jurisdiction,scheme,identifier'))
            expect=hashlib.md5(keys.encode()).hexdigest()
            funding_expected={}
            for cur,amount in c.execute('SELECT currency,amount_awarded FROM grant_unique'):
                funding_expected[cur]=funding_expected.get(cur,Decimal(0))+Decimal(amount)
            grant_count=c.execute('SELECT count(*) FROM grant_unique').fetchone()[0]
            applicant_count=c.execute('SELECT count(*) FROM applicant_public_evidence').fetchone()[0]
            proposal_count=c.execute('SELECT count(*) FROM proposal_route_basis').fetchone()[0]
            music_total=sum((Decimal(r[0]) for r in c.execute('SELECT reported_award_usd FROM music_support_observation WHERE reported_award_usd IS NOT NULL')),Decimal(0))
            music_unknown=c.execute('SELECT count(*) FROM music_support_observation WHERE reported_award_usd IS NULL').fetchone()[0]
            ce_count=c.execute('SELECT count(*) FROM ce_project').fetchone()[0]
            ce_total=sum((Decimal(r[0]) for r in c.execute("SELECT indicative_award_eur FROM ce_project WHERE match_basis<>'bg_only' AND indicative_award_eur IS NOT NULL")),Decimal(0))
            nccs_count=c.execute('SELECT count(*) FROM nccs_paid_reviewable').fetchone()[0]
            nccs_total=sum((Decimal(r[0]) for r in c.execute('SELECT reported_paid_usd FROM nccs_paid_reviewable')),Decimal(0))
        copy_cmds.append('COMMIT;')
        sql('qa_owner','qa_gfi','\n'.join(copy_cmds))
        for table,count in counts.items():check('count_'+table,sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.'+table+';')==str(count))
        md5sql="SELECT md5(string_agg(jurisdiction||'|'||scheme||'|'||identifier,E'\\n' ORDER BY jurisdiction,scheme,identifier)) FROM gfi_432.entity;"
        check('identity_set_exact',sql('qa_owner','qa_gfi',md5sql)==expect)
        check('applicant_provenance_parity',sql('qa_owner','qa_gfi','SELECT sum(records) FROM gfi_432.applicant_evidence_snapshot;')==str(applicant_count))
        check('proposal_provenance_parity',sql('qa_owner','qa_gfi','SELECT sum(source_observations) FROM gfi_432.proposal_review_snapshot;')==str(proposal_count))
        check('music_decimal_parity',Decimal(sql('qa_owner','qa_gfi','SELECT sum(reported_award_usd) FROM gfi_432.music_support_observation;'))==music_total)
        check('music_unknown_preserved',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.music_support_observation WHERE reported_award_usd IS NULL;')==str(music_unknown))
        check('routes_not_qualified',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.funding_route_snapshot WHERE qualified;')=='0')
        check('ce_project_parity',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.ce_project;')==str(ce_count))
        check('ce_project_amount_parity',Decimal(sql('qa_owner','qa_gfi','SELECT music_indicative_project_awards_eur FROM gfi_432.ce_snapshot;'))==ce_total)
        check('ce_coordinator_coverage',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.ce_participant WHERE slot=0;')==str(ce_count))
        check('nccs_reviewable_parity',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.nccs_paid_reviewable;')==str(nccs_count))
        check('nccs_decimal_parity',Decimal(sql('qa_owner','qa_gfi','SELECT sum(reported_paid_usd) FROM gfi_432.nccs_paid_reviewable;'))==nccs_total)
        check('grant_unique_parity',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.grant_unique;')==str(grant_count))
        totals_sql='SELECT currency,reported_awarded FROM gfi_432.funding_awarded_totals ORDER BY currency;'
        def funding_totals(user,db):return {k:Decimal(v) for k,v in (line.split('|') for line in sql(user,db,totals_sql).splitlines())}
        check('grant_amount_parity',funding_totals('qa_owner','qa_gfi')==funding_expected)
        check('grant_base_nonnegative',sql('qa_owner','qa_gfi','UPDATE gfi_432.grant_observation SET amount_awarded=-1;',True))
        check('crosswalk_not_verified',sql('qa_owner','qa_gfi',"SELECT count(*) FROM gfi_432.identity_link WHERE review_state='verified';")=='0')
        check('parent_source_coverage',sql('qa_owner','qa_gfi','SELECT count(*) FROM gfi_432.gleif_relationship r LEFT JOIN gfi_432.snapshot s ON s.id=r.snapshot_id WHERE s.id IS NULL;')=='0')
        check('no_qualified_without_eligibility',sql('qa_owner','qa_gfi',"INSERT INTO gfi_432.opportunity SELECT 'bad',jurisdiction,scheme,identifier,'grant','https://example.org',now(),NULL,NULL,NULL,'unknown','qualified' FROM gfi_432.entity LIMIT 1;",True))
        sql('qa_owner','qa_gfi',"INSERT INTO gfi_432.funding_evidence SELECT 'qa-evidence',jurisdiction,scheme,identifier,'https://example.org',now(),'financial','synthetic QA','verified' FROM gfi_432.entity LIMIT 1;")
        check('missing_period_rejected',sql('qa_owner','qa_gfi',"INSERT INTO gfi_432.financial_fact VALUES('qa-evidence','revenue',NULL,'EUR',1);",True))
        sql('qa_owner','qa_gfi',"INSERT INTO gfi_432.financial_fact VALUES('qa-evidence','revenue','2025-12-31','EUR',1); DELETE FROM gfi_432.financial_fact WHERE evidence_id='qa-evidence'; DELETE FROM gfi_432.funding_evidence WHERE id='qa-evidence';")
        sql('qa_owner','qa_gfi','GRANT USAGE ON SCHEMA gfi_432 TO qa_reader; GRANT SELECT ON gfi_432.research_snapshot,gfi_432.discovery_snapshot,gfi_432.funding_snapshot,gfi_432.funding_awarded_totals,gfi_432.nccs_snapshot,gfi_432.ce_snapshot,gfi_432.music_snapshot,gfi_432.funding_route_snapshot,gfi_432.proposal_review_snapshot,gfi_432.applicant_evidence_snapshot TO qa_reader;')
        view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.research_snapshot;')
        discovery_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.discovery_snapshot;')
        check('reader_discovery_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.discovery_snapshot;')==discovery_view)
        funding_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.funding_snapshot;')
        nccs_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.nccs_snapshot;')
        ce_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.ce_snapshot;')
        music_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.music_snapshot ORDER BY funder;')
        proposal_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.proposal_review_snapshot ORDER BY route_id,checked_on;')
        applicant_view=sql('qa_owner','qa_gfi','SELECT * FROM gfi_432.applicant_evidence_snapshot ORDER BY kind;')
        check('reader_applicant_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.applicant_evidence_snapshot ORDER BY kind;')==applicant_view)
        check('reader_applicant_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.applicant_public_evidence LIMIT 1;',True))
        check('reader_proposal_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.proposal_review_snapshot ORDER BY route_id,checked_on;')==proposal_view)
        check('reader_proposal_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.proposal_source_review LIMIT 1;',True))
        check('reader_music_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.music_snapshot ORDER BY funder;')==music_view)
        check('reader_music_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.music_support_observation LIMIT 1;',True))
        check('reader_ce_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.ce_snapshot;')==ce_view)
        check('reader_ce_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.ce_participant LIMIT 1;',True))
        check('reader_nccs_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.nccs_snapshot;')==nccs_view)
        check('reader_nccs_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.nccs_paid_grant LIMIT 1;',True))
        check('reader_funding_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.funding_snapshot;')==funding_view and funding_totals('qa_reader','qa_gfi')==funding_expected)
        check('reader_grant_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.grant_observation LIMIT 1;',True))
        check('reader_aggregate',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.research_snapshot;')==view)
        check('reader_base_denied',sql('qa_reader','qa_gfi','SELECT * FROM gfi_432.entity LIMIT 1;',True))
        check('reader_write_denied',sql('qa_reader','qa_gfi','DELETE FROM gfi_432.entity;',True))
        backup=scratch/'gfi.dump';cli('pg_dump',[*dbargs('qa_owner','qa_gfi'),'-Fc','--schema=gfi_432','--no-acl','--no-owner','-f',backup],user='qa_owner')
        sql('qa_bootstrap','postgres','CREATE DATABASE qa_restore OWNER qa_owner;')
        sql('qa_bootstrap','postgres','REVOKE ALL ON DATABASE qa_restore FROM PUBLIC; GRANT CONNECT ON DATABASE qa_restore TO qa_reader;')
        cli('pg_restore',[*dbargs('qa_owner','qa_restore'),'--exit-on-error','--no-owner','--no-acl','--single-transaction',backup],user='qa_owner')
        check('restore_all_projected_counts',all(sql('qa_owner','qa_restore','SELECT count(*) FROM gfi_432.'+t+';')==str(n) for t,n in counts.items()))
        check('restore_reader_denied_before_grant',sql('qa_reader','qa_restore','SELECT * FROM gfi_432.entity LIMIT 1;',True))
        check('restore_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.research_snapshot;')==view)
        check('restore_identity_set',sql('qa_owner','qa_restore',md5sql)==expect)
        check('restore_discovery_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.discovery_snapshot;')==discovery_view)
        check('restore_funding_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.funding_snapshot;')==funding_view and funding_totals('qa_owner','qa_restore')==funding_expected)
        check('restore_nccs_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.nccs_snapshot;')==nccs_view)
        check('restore_ce_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.ce_snapshot;')==ce_view)
        check('restore_music_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.music_snapshot ORDER BY funder;')==music_view)
        check('restore_proposal_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.proposal_review_snapshot ORDER BY route_id,checked_on;')==proposal_view)
        check('restore_applicant_aggregate',sql('qa_owner','qa_restore','SELECT * FROM gfi_432.applicant_evidence_snapshot ORDER BY kind;')==applicant_view)
        check('source_unchanged',sha(source)==before)
        result={'status':'PASS','server':version,'checks':checks,'table_counts':counts,'schema_sha256':sha(ROOT/'postgres.sql'),'sources_schema_sha256':sha(ROOT/'postgres_002_sources.sql'),'funding_schema_sha256':sha(ROOT/'postgres_003_funding.sql'),'nccs_schema_sha256':sha(ROOT/'postgres_004_nccs.sql'),'ce_schema_sha256':sha(ROOT/'postgres_005_creative_europe.sql'),'music_schema_sha256':sha(ROOT/'postgres_006_music.sql'),'proposal_schema_sha256':sha(ROOT/'postgres_007_proposal.sql'),'applicant_schema_sha256':sha(ROOT/'postgres_008_applicant.sql'),'source_sha256':before,'private_rows_exported_to_git':False,'production_changed':False}
        if export_bundle:
            out=ROOT/'state/deploy';out.mkdir(exist_ok=True,parents=True)
            d=sha(backup);target=out/('gfi_432-'+d+'.dump')
            if target.exists():
                if sha(target)!=d:raise ValueError('BUNDLE_HASH_COLLISION')
            else:
                tmp=out/('gfi_432-'+d+'.part')
                if tmp.exists():raise ValueError('BUNDLE_PART_EXISTS')
                try:
                    shutil.copyfile(backup,tmp)
                    if sha(tmp)!=d:raise ValueError('BUNDLE_COPY_HASH')
                    os.replace(tmp,target)
                finally:
                    if tmp.exists():tmp.unlink()
            check('deployment_bundle_hash',sha(target)==d)
            result['deployment_bundle']={'filename':target.name,'sha256':d,'bytes':target.stat().st_size,
              'scope':'private_gfi_432_schema_only','restore_flags':['--no-owner','--no-acl','--single-transaction','--exit-on-error'],'live_restore_authorized':False}
    finally:
        if data.exists() and (started or not cli('pg_ctl',['-D',data,'status'],fail=True)):
            cli('pg_ctl',['-D',data,'-w','-t','20','-m','fast','stop'])
        shutil.rmtree(scratch)
    result['scratch_removed']=not scratch.exists()
    return result
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--export-bundle',action='store_true');a=p.parse_args()
    r=run(a.export_bundle);print(json.dumps(r,indent=2))
    (ROOT/'state/pg18-qa.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    if a.export_bundle:
        out=ROOT/'state/deploy'/('manifest-'+r['deployment_bundle']['sha256']+'.json')
        out.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
