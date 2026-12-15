
import fs from 'node:fs';import path from 'node:path';import os from 'node:os';import crypto from 'node:crypto';import net from 'node:net';import cp from 'node:child_process';
const bin='C:/Program Files/PostgreSQL/18/bin',ref='17f7cfa636141616351ed36f862955a9e6eb1d6e',sqlPath='integrations/finance/revenue-os/001_evidence.sql';
const dest=path.resolve('../432-Patreon-QA-evidence-20261214'),qa=fs.mkdtempSync(path.join(os.tmpdir(),'432-pg18-qa-')),data=path.join(qa,'data'),log=path.join(qa,'postgres.log'),pwfile=path.join(qa,'init.pw');
const secrets=Array.from({length:3},()=>crypto.randomBytes(24).toString('hex')),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const results=[];let started=false,port;const record=(name,ok,detail)=>{results.push({name,ok,detail});console.log(name,ok?'PASS':'FAIL',detail??'')};
function run(cmd,args=[],opts={}){return cp.spawnSync(path.join(bin,cmd+'.exe'),args,{encoding:'utf8',timeout:45000,windowsHide:true,...opts})}
function must(cmd,args,opts){const r=run(cmd,args,opts);if(r.status!==0)throw Error(cmd+' failed '+(r.error?.message??r.stderr??'').slice(0,500));return r.stdout.trim()}
function query(user,db,sql,password,expect=null){let r=run('psql',['-X','-qAt','-v','ON_ERROR_STOP=1','-v','VERBOSITY=terse','-h','127.0.0.1','-p',String(port),'-U',user,'-d',db],{env:{...process.env,PGPASSWORD:password,PGCONNECT_TIMEOUT:'4'},input:sql});if(expect===null){if(r.status!==0)throw Error('SQL '+r.stderr.slice(0,350));return r.stdout.trim().replace(/\r\n/g,'\n')}return r.status!==0&&r.stderr.includes(expect)}
const root=(db,sql,expect=null)=>query('qa_bootstrap',db,sql,secrets[0],expect),owner=(db,sql,expect=null)=>query('qa_owner',db,sql,secrets[1],expect),reader=(db,sql,expect=null)=>query('qa_reader',db,sql,secrets[2],expect);
const H='a'.repeat(64),J='b'.repeat(64),K='c'.repeat(64),table='revenue_432.reported_observation',reports='revenue_432.source_report',reviewed='revenue_432.reviewed_observation',view='revenue_432.reviewed_reported_metrics';
function check(name,ok,detail){record(name,!!ok,detail);if(!ok)throw Error('gate '+name)}
try{
 const git=cp.spawnSync('git',['show',ref+':'+sqlPath],{encoding:null,timeout:10000});if(git.status!==0)throw Error('git source');const schema=git.stdout;
 check('source_parity',sha(schema)==='0a2b4d7d42ad2713c3240490b996276653a646fd31d829af82b179ca547b97f2',sha(schema));
 const ver=must('postgres',['--version']);check('postgresql_18',/^postgres \(PostgreSQL\) 18\./.test(ver),ver);
 const server=net.createServer();await new Promise((ok,fail)=>{server.once('error',fail);server.listen(0,'127.0.0.1',ok)});port=server.address().port;await new Promise(ok=>server.close(ok));
 fs.writeFileSync(pwfile,secrets[0]+'\n',{mode:0o600});
 must('initdb',['-D',data,'-U','qa_bootstrap','--pwfile='+pwfile,'--auth-host=scram-sha-256','--auth-local=scram-sha-256','--encoding=UTF8','--locale=C','--no-instructions','--no-sync']);fs.unlinkSync(pwfile);
 must('pg_ctl',['-D',data,'-l',log,'-o','-h 127.0.0.1 -p '+port,'-w','-t','20','start']);started=true;
 check('loopback_only',root('postgres','SHOW listen_addresses;')==='127.0.0.1');
 check('server_version',root('postgres','SHOW server_version_num;').startsWith('18'));
 root('postgres',"CREATE ROLE qa_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '"+secrets[1]+"'; CREATE ROLE qa_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '"+secrets[2]+"';");
 root('postgres','CREATE DATABASE qa_revenue OWNER qa_owner;');
 root('postgres','REVOKE ALL ON DATABASE qa_revenue FROM PUBLIC; GRANT CONNECT ON DATABASE qa_revenue TO qa_reader;');
 check('owner_not_superuser',owner('qa_revenue',"SELECT NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole FROM pg_roles WHERE rolname=current_user;")==='t');
 owner('qa_revenue',schema.toString('utf8'));owner('qa_revenue',schema.toString('utf8'));check('migration_repeatable',owner('qa_revenue',"SELECT count(*) FROM information_schema.tables WHERE table_schema='revenue_432';")==='4');
 owner('qa_revenue',"INSERT INTO "+reports+"(source,report_sha256,report_schema,warning_count,source_hashes) VALUES ('patreon','"+H+"','432-revenue-observations/1',0,'{}'),('patreon','"+J+"','432-revenue-observations/1',0,'{}'),('bandcamp','"+K+"','432-revenue-observations/1',0,'{}');");
 function obs(src,hash,period,curr,metric,amount,cal){return "INSERT INTO "+table+" VALUES ('"+src+"','"+hash+"','"+period+"','"+curr+"','"+metric+"',"+amount+",'"+cal+"');"}
 owner('qa_revenue',obs('patreon',H,'2026-01-01','USD','gross_earnings',12.34,'America/Los_Angeles'));
 owner('qa_revenue',obs('patreon',J,'2026-01-01','USD','gross_earnings',13.37,'America/Los_Angeles'));
 owner('qa_revenue',obs('bandcamp',K,'2026-01-01','EUR','gross_digital_sales_ex_tax',7.77,'UTC'));
 check('duplicate_observation_rejected',owner('qa_revenue',obs('patreon',H,'2026-01-01','USD','gross_earnings',12.34,'America/Los_Angeles'),'duplicate key'));
 check('wrong_calendar_rejected',owner('qa_revenue',obs('patreon',H,'2026-02-01','USD','gross_earnings',5,'UTC'),'check constraint'));
 check('wrong_metric_rejected',owner('qa_revenue',obs('bandcamp',K,'2026-02-01','USD','gross_earnings',5,'UTC'),'check constraint'));
 check('wrong_period_rejected',owner('qa_revenue',obs('patreon',H,'2026-02-02','USD','gross_earnings',5,'America/Los_Angeles'),'check constraint'));
 check('wrong_currency_rejected',owner('qa_revenue',obs('patreon',H,'2026-02-01','usd','gross_earnings',5,'America/Los_Angeles'),'check constraint'));
 check('missing_source_rejected',owner('qa_revenue',obs('patreon',K,'2026-02-01','USD','gross_earnings',5,'America/Los_Angeles'),'foreign key constraint'));
 check('unreviewed_not_visible',owner('qa_revenue','SELECT count(*) FROM '+view+';')==='0');
 function review(src,hash,curr,metric){return "INSERT INTO "+reviewed+"(source,period,currency,metric,report_sha256,review_reference) VALUES ('"+src+"','2026-01-01','"+curr+"','"+metric+"','"+hash+"','SYNTHETIC-QA');"}
 owner('qa_revenue',review('patreon',J,'USD','gross_earnings'));owner('qa_revenue',review('bandcamp',K,'EUR','gross_digital_sales_ex_tax'));
 check('second_reviewed_revision_rejected',owner('qa_revenue',review('patreon',H,'USD','gross_earnings'),'duplicate key'));
 check('revision_not_summed',owner('qa_revenue',"SELECT amount FROM "+view+" WHERE source='patreon';")==='13.37');
 const currencySQL="SELECT currency||'='||amount FROM "+view+" ORDER BY currency;";
 const currencies=owner('qa_revenue',currencySQL);check('separate_currency_rows',currencies==='EUR=7.77\nUSD=13.37',JSON.stringify(currencies));
 check('evidence_not_bank_verified',owner('qa_revenue',"SELECT count(*) FROM "+view+" WHERE evidence_state='reported_reviewed_not_bank_verified';")==='2');
 owner('qa_revenue','GRANT USAGE ON SCHEMA revenue_432 TO qa_reader; GRANT SELECT ON '+view+' TO qa_reader;');
 check('reader_view_only',reader('qa_revenue','SELECT count(*) FROM '+view+';')==='2');
 check('reader_base_table_denied',reader('qa_revenue','SELECT count(*) FROM '+table+';','permission denied'));
 check('reader_no_write_privilege',reader('qa_revenue',"SELECT NOT has_table_privilege(current_user,'revenue_432.reviewed_reported_metrics','DELETE') AND NOT has_table_privilege(current_user,'revenue_432.reported_observation','DELETE');")==='t');
 check('reader_base_write_denied',reader('qa_revenue','DELETE FROM '+table+';','permission denied'));
 const denied=reader('qa_revenue','DELETE FROM '+view+';','permission denied')||reader('qa_revenue','DELETE FROM '+view+';','cannot delete from view');check('reader_view_write_denied',denied);
 check('reader_no_data_changed',owner('qa_revenue','SELECT count(*) FROM '+table+';')==='3'&&owner('qa_revenue','SELECT count(*) FROM '+view+';')==='2');
 check('reader_schema_ddl_denied',reader('qa_revenue','CREATE TABLE revenue_432.nope(i int);','permission denied'));

 const settlement=fs.readFileSync('integrations/finance/revenue-os/002_settlement.sql','utf8');
 check('settlement_source_hash',sha(Buffer.from(settlement))==='863ac7e21e279f368a94ecf021f551e8b99875ba11519bdd481b05dd7a9782cf');
 owner('qa_revenue',settlement);owner('qa_revenue',settlement);
 const eTable='revenue_432.settlement_evidence',pTable='revenue_432.payout_claim',rTable='revenue_432.receipt_observation',mTable='revenue_432.settlement_match',sView='revenue_432.reviewed_settlement_monthly';
 const hash=n=>String(n).padStart(64,'0'),refReview=hash(99);
 function ev(n,kind){return "INSERT INTO "+eTable+"(evidence_sha256,evidence_kind,review_ref_sha256) VALUES ('"+hash(n)+"','"+kind+"','"+refReview+"');"}
 for(const [n,k] of [[1,'patreon_payout_statement'],[2,'bandcamp_payout_statement'],[3,'bank_statement'],[4,'paypal_statement']])owner('qa_revenue',ev(n,k));
 check('settlement_email_not_official_evidence',owner('qa_revenue',ev(5,'email_notice'),'check constraint'));
 check('same_evidence_cannot_have_two_roles',owner('qa_revenue',ev(1,'bank_statement'),'duplicate key'));
 function payout(src,n,curr,amt,e,k){return "INSERT INTO "+pTable+" VALUES ('"+src+"','"+hash(n)+"','2026-01-31','"+curr+"',"+amt+",'"+hash(e)+"','"+k+"');"}
 function receipt(rail,n,curr,amt,e,k){return "INSERT INTO "+rTable+" VALUES ('"+rail+"','"+hash(n)+"','2026-02-01','"+curr+"',"+amt+",'"+hash(e)+"','"+k+"');"}
 function match(src,p,rail,r,curr,amt){return "INSERT INTO "+mTable+"(source,payout_ref_sha256,rail,receipt_ref_sha256,currency,amount,review_ref_sha256) VALUES ('"+src+"','"+hash(p)+"','"+rail+"','"+hash(r)+"','"+curr+"',"+amt+",'"+refReview+"');"}
 owner('qa_revenue',payout('patreon',11,'USD',13.12,1,'patreon_payout_statement'));
 owner('qa_revenue',payout('bandcamp',12,'EUR',13.12,2,'bandcamp_payout_statement'));
 owner('qa_revenue',payout('bandcamp',13,'USD',13.12,2,'bandcamp_payout_statement'));
 owner('qa_revenue',receipt('paypal',21,'USD',13.12,4,'paypal_statement'));
 owner('qa_revenue',receipt('bank',22,'EUR',13.12,3,'bank_statement'));
 owner('qa_revenue',receipt('bank',23,'USD',13.12,3,'bank_statement'));
 owner('qa_revenue',receipt('bank',24,'USD',10,3,'bank_statement'));
 check('wrong_provider_evidence_denied',owner('qa_revenue',payout('bandcamp',14,'USD',1,1,'patreon_payout_statement'),'check constraint'));
 check('platform_statement_not_receipt',owner('qa_revenue',receipt('bank',25,'USD',1,1,'bank_statement'),'foreign key constraint'));
 check('paypal_not_bank',owner('qa_revenue',receipt('bank',25,'USD',1,4,'paypal_statement'),'check constraint'));
 check('negative_receipt_denied',owner('qa_revenue',receipt('bank',25,'USD',-1,3,'bank_statement'),'check constraint'));
 check('nan_receipt_denied',owner('qa_revenue',receipt('bank',25,'USD',"'NaN'",3,'bank_statement'),'check constraint'));
 check('duplicate_payout_denied',owner('qa_revenue',payout('patreon',11,'USD',13.12,1,'patreon_payout_statement'),'duplicate key'));
 check('unmatched_not_reported',owner('qa_revenue','SELECT count(*) FROM '+sView+';')==='0');
 check('mismatch_currency_denied',owner('qa_revenue',match('patreon',11,'bank',22,'USD',13.12),'foreign key constraint'));
 check('mismatch_amount_denied',owner('qa_revenue',match('patreon',11,'bank',24,'USD',13.12),'foreign key constraint'));
 owner('qa_revenue',match('patreon',11,'paypal',21,'USD',13.12));
 owner('qa_revenue',match('bandcamp',12,'bank',22,'EUR',13.12));
 check('one_payout_one_receipt',owner('qa_revenue',match('patreon',11,'bank',23,'USD',13.12),'duplicate key'));
 check('one_receipt_one_payout_across_providers',owner('qa_revenue',match('bandcamp',13,'paypal',21,'USD',13.12),'duplicate key'));
 const settlementSQL="SELECT source||'|'||rail||'|'||credited_month||'|'||currency||'|'||matched_receipts||'|'||matched_amount||'|'||evidence_state FROM "+sView+" ORDER BY source;";
 const expectedSettlement='bandcamp|bank|2026-02-01|EUR|1|13.12|reviewed_bank_statement_match\npatreon|paypal|2026-02-01|USD|1|13.12|reviewed_paypal_statement_match_not_bank';
 check('separate_receipt_month_currency_rail_and_evidence',owner('qa_revenue',settlementSQL)===expectedSettlement);
 owner('qa_revenue','GRANT SELECT ON '+sView+' TO qa_reader;');
 check('settlement_reader_aggregate',reader('qa_revenue',settlementSQL)===expectedSettlement);
 check('settlement_reader_base_denied',reader('qa_revenue','SELECT * FROM '+mTable+';','permission denied'));
 check('settlement_reader_write_denied',reader('qa_revenue','DELETE FROM '+mTable+';','permission denied'));
 check('settlement_reader_no_dml',reader('qa_revenue',"SELECT NOT has_table_privilege(current_user,'revenue_432.reviewed_settlement_monthly','INSERT') AND NOT has_table_privilege(current_user,'revenue_432.settlement_match','DELETE');")==='t');

 const dump=path.join(qa,'qa.dump');must('pg_dump',['-Fc','-h','127.0.0.1','-p',String(port),'-U','qa_owner','-d','qa_revenue','-f',dump],{env:{...process.env,PGPASSWORD:secrets[1]}});check('backup_created',fs.statSync(dump).size>0);
 root('postgres','CREATE DATABASE qa_restore OWNER qa_owner;');root('postgres','REVOKE ALL ON DATABASE qa_restore FROM PUBLIC; GRANT CONNECT ON DATABASE qa_restore TO qa_reader;');
 must('pg_restore',['--exit-on-error','-h','127.0.0.1','-p',String(port),'-U','qa_owner','-d','qa_restore',dump],{env:{...process.env,PGPASSWORD:secrets[1]}});
 check('restore_observations',owner('qa_restore','SELECT count(*) FROM '+table+';')==='3');
 check('restore_view_and_acl',reader('qa_restore',currencySQL)==='EUR=7.77\nUSD=13.37'&&reader('qa_restore','SELECT count(*) FROM '+table+';','permission denied'));
 check('settlement_restore_rows_acl',reader('qa_restore',settlementSQL)===expectedSettlement&&reader('qa_restore','SELECT * FROM '+mTable+';','permission denied')&&owner('qa_restore','SELECT count(*) FROM '+rTable+';')==='4');
}catch(e){record('execution',false,String(e.message).replaceAll(secrets[0],'[redacted]').replaceAll(secrets[1],'[redacted]').replaceAll(secrets[2],'[redacted]').slice(0,500));process.exitCode=1}
finally{
 if(started){const stop=run('pg_ctl',['-D',data,'-w','-t','20','-m','fast','stop']);record('isolated_instance_stopped',stop.status===0);if(stop.status!==0){process.exitCode=1;console.log('Retained isolated test directory for cleanup');}else{fs.rmSync(qa,{recursive:true,force:true});record('synthetic_cluster_removed',!fs.existsSync(qa))}}
 else{if(fs.existsSync(pwfile))fs.unlinkSync(pwfile);if(!fs.existsSync(path.join(data,'postmaster.pid'))){fs.rmSync(qa,{recursive:true,force:true});record('synthetic_cluster_removed',!fs.existsSync(qa))}else{record('cleanup_pending',false);process.exitCode=1}}
 fs.writeFileSync(path.join(dest,'revenue-pg18-settlement-qa-20261215.json'),JSON.stringify({ref,scope:'isolated synthetic PostgreSQL on Lenovo; no production DB touched',results},null,2));
 console.log('SUMMARY',JSON.stringify({pass:results.filter(x=>x.ok).length,fail:results.filter(x=>!x.ok).length}))
}
