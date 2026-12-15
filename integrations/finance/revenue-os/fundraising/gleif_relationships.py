"""GLEIF Level 2: bounded parent/exception discovery for priority EIK candidates."""
import argparse,hashlib,json,re,time
from pathlib import Path
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot,txt
from international import INTERNATIONAL_SCHEMA,fetch,valid_lei,parse_gleif
from gleif_bg import SCHEMA_X,digest,validate_batch,save_raw

SCHEMA_R="""
CREATE TABLE IF NOT EXISTS gleif_relationship(
 batch_id TEXT NOT NULL, eik TEXT NOT NULL, child_lei TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('direct','ultimate')),
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id),
 result_state TEXT NOT NULL CHECK(result_state IN ('reported_relationship','reporting_exception')),
 parent_lei TEXT, relationship_status TEXT, registration_status TEXT,
 corroboration TEXT, exception_reason TEXT, valid_from TEXT, valid_to TEXT,
 source_as_of TEXT NOT NULL, source_url TEXT NOT NULL, source_record_id TEXT NOT NULL,
 PRIMARY KEY(batch_id,eik,child_lei,kind),
 FOREIGN KEY(batch_id,eik,child_lei) REFERENCES identity_candidate(batch_id,eik,lei),
 CHECK((result_state='reported_relationship' AND parent_lei IS NOT NULL AND exception_reason IS NULL)
 OR (result_state='reporting_exception' AND parent_lei IS NULL AND exception_reason IS NOT NULL)));
"""
BASE="https://api.gleif.org/api/v1/lei-records/"
KINDS={"direct":("IS_DIRECTLY_CONSOLIDATED_BY","DIRECT_ACCOUNTING_CONSOLIDATION_PARENT"),
       "ultimate":("IS_ULTIMATELY_CONSOLIDATED_BY","ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT")}
def strict_raw(root,name):
    if not re.fullmatch(r"[a-zA-Z0-9_]+-[0-9a-f]{64}\.json",name):raise ValueError("RAW_NAME")
    p=root/name
    data=p.read_bytes()
    if digest(data)!=name[-69:-5]:raise ValueError("RAW_HASH")
    return data
def manifest_data(manifest):
    m=json.loads(manifest.read_text(encoding="utf-8"));p=manifest.parent
    auth=strict_raw(p,m["authority"]);pages=[strict_raw(p,n) for n in m["pages"]]
    sig,_=validate_batch(pages,auth,m["size"])
    bid=digest(json.dumps([digest(auth),*[digest(b) for b in pages]],separators=(",",":")).encode())
    if bid!=m["batch"]:raise ValueError("BATCH_HASH")
    return bid,sig[0],pages
def plan(c,bid,pages,limit=50):
    if type(limit) is not int or not 1<=limit<=50:raise ValueError("LIMIT")
    q="""SELECT i.eik,i.lei,min(l.rank) rank FROM identity_candidate i
        JOIN legacy_rank l ON l.identifier=i.eik
        WHERE i.batch_id=? AND i.state='review_required' AND l.list_kind='batch50'
        GROUP BY i.eik,i.lei ORDER BY min(l.rank),i.eik LIMIT ?"""
    targets=c.execute(q,(bid,limit)).fetchall()
    if len(targets)>50:raise ValueError("TARGET_LIMIT")
    selected={r[1] for r in targets};records={}
    for page in pages:
        for x in json.loads(page)["data"]:
            if x["id"] in selected:records[x["id"]]=x
    if set(records)!=selected:raise ValueError("MISSING_CHILD")
    requests=[];missing=[]
    for eik,lei,rank in targets:
        if not valid_lei(lei):raise ValueError("CHILD_LEI")
        for kind in KINDS:
            links=records[lei].get("relationships",{}).get(kind+"-parent",{}).get("links",{})
            rel=links.get("relationship-record");exc=links.get("reporting-exception")
            if rel and exc:raise ValueError("AMBIGUOUS_LINK")
            if not rel and not exc:
                missing.append((eik,lei,kind));continue
            mode="relationship" if rel else "exception"
            expected=BASE+lei+"/"+kind+"-parent-"+("relationship" if rel else "reporting-exception")
            if (rel or exc)!=expected:raise ValueError("UNEXPECTED_URL")
            requests.append((eik,lei,kind,mode,expected))
    return requests,missing,len(targets)
def parse(data,lei,kind,mode,asof):
    if not valid_lei(lei) or kind not in KINDS or mode not in ("relationship","exception"):raise ValueError("REQUEST")
    d=json.loads(data)
    if d["meta"]["goldenCopy"]["publishDate"]!=asof:raise ValueError("SNAPSHOT_DRIFT")
    row=d["data"];a=row["attributes"];record=txt(row["id"],500)
    if not record:raise ValueError("RECORD_ID")
    if mode=="relationship":
        r=a["relationship"];reg=a["registration"];start=r["startNode"];end=r["endNode"]
        if row["type"]!="relationship-records" or r["type"]!=KINDS[kind][0] or start!={"id":lei,"type":"LEI"} or end["type"]!="LEI" or not valid_lei(end["id"]) or end["id"]==lei:raise ValueError("RELATIONSHIP")
        return ("reported_relationship",end["id"],txt(r["status"]),txt(reg["status"]),txt(reg.get("corroborationLevel")),None,txt(a.get("validFrom")),txt(a.get("validTo")),asof,record)
    if row["type"]!="reporting-exceptions" or a["lei"]!=lei or a["category"]!=KINDS[kind][1] or not txt(a["reason"]):raise ValueError("EXCEPTION")
    return ("reporting_exception",None,None,None,None,txt(a["reason"]),txt(a.get("validFrom")),txt(a.get("validTo")),asof,record)
def parse_parent(data,lei,asof):
    d=json.loads(data);row=d["data"]
    if d["meta"]["goldenCopy"]["publishDate"]!=asof or row["id"]!=lei:raise ValueError("PARENT_SNAPSHOT")
    country=row["attributes"]["entity"]["legalAddress"]["country"]
    if not re.fullmatch(r"[A-Z]{2}",country):raise ValueError("PARENT_COUNTRY")
    # Use the same Level 1 projection; original single-record bytes remain the source hash.
    n,rows=parse_gleif(json.dumps({"data":[row],"meta":d["meta"]}).encode(),country,1)
    if n!=1 or len(rows)!=1:raise ValueError("PARENT_PROFILE")
    return rows[0]
def ingest(c,bid,asof,requests,responses,parents):
    if len(requests)!=len(responses):raise ValueError("INCOMPLETE")
    parsed=[]
    for req,data in zip(requests,responses):
        eik,lei,kind,mode,url=req
        result=parse(data,lei,kind,mode,asof)
        expected=BASE+lei+"/"+kind+"-parent-"+("relationship" if mode=="relationship" else "reporting-exception")
        if url!=expected:raise ValueError("SOURCE_URL")
        parsed.append((req,data,result))
    needed={r[1] for _,_,r in parsed if r[1]}
    if needed!=set(parents):raise ValueError("PARENT_SET")
    parent_rows={k:parse_parent(v,k,asof) for k,v in parents.items()}
    with c:
        for lei,data in parents.items():
            row=parent_rows[lei]
            sid,new=begin_snapshot(c,"gleif_parent_profile",digest(data),1)
            if new:
                c.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?)",row[:3])
                c.execute("INSERT INTO international_detail VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(sid,1,*row))
        for req,data,r in parsed:
            eik,lei,kind,mode,url=req
            sid,_=begin_snapshot(c,"gleif_parent_"+kind+"_"+mode,digest(data),1)
            existing=c.execute("SELECT snapshot_id FROM gleif_relationship WHERE batch_id=? AND eik=? AND child_lei=? AND kind=?",(bid,eik,lei,kind)).fetchone()
            if existing:
                if existing[0]!=sid:raise ValueError("RELATION_CONFLICT")
                continue
            c.execute("INSERT INTO gleif_relationship VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(bid,eik,lei,kind,sid,*r[:-1],url,r[-1]))
    return len(parsed)
def report(c,bid):
    return {"rows":c.execute("SELECT count(*) FROM gleif_relationship WHERE batch_id=?",(bid,)).fetchone()[0],
        "states":dict(c.execute("SELECT result_state,count(*) FROM gleif_relationship WHERE batch_id=? GROUP BY result_state",(bid,))),
        "distinct_parents":c.execute("SELECT count(DISTINCT parent_lei) FROM gleif_relationship WHERE batch_id=?",(bid,)).fetchone()[0],
        "reported_active":c.execute("SELECT count(*) FROM gleif_relationship WHERE batch_id=? AND relationship_status='ACTIVE' AND registration_status='PUBLISHED'",(bid,)).fetchone()[0],
        "exception_reasons":dict(c.execute("SELECT exception_reason,count(*) FROM gleif_relationship WHERE batch_id=? AND result_state='reporting_exception' GROUP BY exception_reason",(bid,)))}
def run(c,manifest,limit):
    bid,asof,pages=manifest_data(manifest);requests,missing,nt=plan(c,bid,pages,limit)
    if not requests:raise ValueError("NO_REQUESTS")
    rawdir=manifest.parent
    # Reuse a completed frozen manifest rather than repeat requests.
    output=rawdir/("gleif-relationships-"+bid+"-"+str(limit)+".json")
    if output.exists():
        m=json.loads(output.read_text(encoding="utf-8"))
        if m["batch"]!=bid or m["asof"]!=asof or m["requests"]!=[list(r) for r in requests]:raise ValueError("REPLAY_PLAN")
        responses=[strict_raw(rawdir,n) for n in m["responses"]]
        parents={k:strict_raw(rawdir,v) for k,v in m["parents"].items()}
    else:
        responses=[];names=[];parents={};parent_names={}
        for i,req in enumerate(requests,1):
            _,lei,kind,mode,url=req
            data=fetch(url);r=parse(data,lei,kind,mode,asof)
            responses.append(data);names.append(save_raw(rawdir,"gleif_relation",data))
            if r[1] and r[1] not in parents:
                time.sleep(0.35)
                raw=fetch(BASE+r[1]);parse_parent(raw,r[1],asof)
                parents[r[1]]=raw;parent_names[r[1]]=save_raw(rawdir,"gleif_parent",raw)
            if i%10==0 or i==len(requests):print("RELATION",i,"of",len(requests),flush=True)
            time.sleep(0.35)
        output.write_text(json.dumps({"batch":bid,"asof":asof,"requests":requests,"responses":names,"parents":parent_names},indent=2),encoding="utf-8")
    ingest(c,bid,asof,requests,responses,parents)
    return {**report(c,bid),"priority_targets":nt,"not_published_links":len(missing),"requests":len(requests),"review_state":"source_claim_not_legal_identity_review"}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--limit",type=int,default=50)
    a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+INTERNATIONAL_SCHEMA+SCHEMA_X+SCHEMA_R)
        print(json.dumps(run(c,a.manifest,a.limit),indent=2))
