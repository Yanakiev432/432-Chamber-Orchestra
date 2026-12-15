"""Bounded full BG legal-address GLEIF snapshot; exact-ID review candidates only."""
import argparse,hashlib,json,re,time,urllib.parse
from pathlib import Path
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot,bg_eik
from international import INTERNATIONAL_SCHEMA,fetch,parse_gleif
AUTH_URL="https://api.gleif.org/api/v1/registration-authorities/RA000065"
SCHEMA_X="""
CREATE TABLE IF NOT EXISTS gleif_bg_batch(
 id TEXT PRIMARY KEY, source_as_of TEXT NOT NULL, raw_count INTEGER NOT NULL,
 projected_count INTEGER NOT NULL, authority_sha256 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS gleif_bg_page(
 batch_id TEXT NOT NULL REFERENCES gleif_bg_batch(id), page_number INTEGER NOT NULL,
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), PRIMARY KEY(batch_id,page_number));
CREATE TABLE IF NOT EXISTS identity_candidate(
 batch_id TEXT NOT NULL REFERENCES gleif_bg_batch(id),
 snapshot_id TEXT NOT NULL, row_number INTEGER NOT NULL,
 bg_jurisdiction TEXT NOT NULL DEFAULT 'BG' CHECK(bg_jurisdiction='BG'),
 bg_scheme TEXT NOT NULL DEFAULT 'EIK' CHECK(bg_scheme='EIK'), eik TEXT NOT NULL,
 lei_jurisdiction TEXT NOT NULL DEFAULT 'GLOBAL' CHECK(lei_jurisdiction='GLOBAL'),
 lei_scheme TEXT NOT NULL DEFAULT 'LEI' CHECK(lei_scheme='LEI'), lei TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('review_required','conflicting_lei')),
 PRIMARY KEY(batch_id,eik,lei),
 FOREIGN KEY(snapshot_id,row_number) REFERENCES international_detail(snapshot_id,row_number),
 FOREIGN KEY(bg_jurisdiction,bg_scheme,eik) REFERENCES entity(jurisdiction,scheme,identifier),
 FOREIGN KEY(lei_jurisdiction,lei_scheme,lei) REFERENCES entity(jurisdiction,scheme,identifier));
"""
def url(page,size=200):
    if type(page) is not int or not 1<=page<=40 or type(size) is not int or not 1<=size<=200:raise ValueError("PAGE_BOUND")
    return "https://api.gleif.org/api/v1/lei-records?"+urllib.parse.urlencode({"filter[entity.legalAddress.country]":"BG","page[size]":size,"page[number]":page})
def digest(b):return hashlib.sha256(b).hexdigest()
def authority(raw):
    a=json.loads(raw)["data"];v=a["attributes"]
    if a["id"]!="RA000065" or v["code"]!="RA000065" or v["internationalName"]!="Commercial Register" or not any(x["countryCode"]=="BG" for x in v["jurisdictions"]):raise ValueError("AUTHORITY")
def inspect_page(data,page,size,expected=None):
    d=json.loads(data);m=d["meta"];p=m["pagination"];asof=m["goldenCopy"]["publishDate"]
    total=p["total"];last=p["lastPage"]
    if type(total) is not int or not 0<total<=8000 or last!=(total+size-1)//size or p["perPage"]!=size or p["currentPage"]!=page or not 1<=page<=last:raise ValueError("PAGINATION")
    if len(d["data"])!=min(size,total-(page-1)*size) or p["from"]!=(page-1)*size+1 or p["to"]!=min(page*size,total):raise ValueError("PAGE_COUNT")
    signature=(asof,total,last,size)
    if expected is not None and signature!=expected:raise ValueError("SNAPSHOT_DRIFT")
    n,rows=parse_gleif(data,"BG",size)
    ids=[r["id"] for r in d["data"]]
    if len(set(ids))!=len(ids):raise ValueError("DUPLICATE_PAGE")
    return signature,ids,rows
def validate_batch(pages,auth,size=200):
    authority(auth);sig=None;ids=set();parsed=[]
    for page,data in enumerate(pages,1):
        sig,new,rows=inspect_page(data,page,size,sig)
        if ids.intersection(new):raise ValueError("DUPLICATE_BATCH")
        ids.update(new);parsed.append((data,rows))
    if not sig or len(pages)!=sig[2] or len(ids)!=sig[1]:raise ValueError("INCOMPLETE_BATCH")
    return sig,parsed
def ingest_batch(c,pages,auth,size=200):
    sig,parsed=validate_batch(pages,auth,size)
    bid=digest(json.dumps([digest(auth),*[digest(b) for b in pages]],separators=(",",":")).encode())
    with c:
        if c.execute("SELECT 1 FROM gleif_bg_batch WHERE id=?",(bid,)).fetchone():return bid
        c.execute("INSERT INTO gleif_bg_batch VALUES(?,?,?,?,?)",(bid,sig[0],sig[1],sum(len(rows) for _,rows in parsed),digest(auth)))
        matches=[]
        for i,(data,rows) in enumerate(parsed,1):
            sid,new=begin_snapshot(c,"gleif_BG",digest(data),len(json.loads(data)["data"]))
            if new:
                for j,r in enumerate(rows,1):
                    c.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?)",r[:3])
                    c.execute("INSERT INTO international_detail VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(sid,j,*r))
            c.execute("INSERT INTO gleif_bg_page VALUES(?,?,?)",(bid,i,sid))
            for j,r in enumerate(rows,1):
                eik=r[7]
                if r[5]=="BG" and r[6]=="RA000065" and bg_eik(eik) and c.execute("SELECT 1 FROM entity WHERE jurisdiction='BG' AND scheme='EIK' AND identifier=?",(eik,)).fetchone():
                    matches.append((sid,j,eik,r[2]))
        counts={}
        for _,_,eik,lei in matches:counts.setdefault(eik,set()).add(lei)
        for sid,j,eik,lei in matches:
            c.execute("INSERT INTO identity_candidate(batch_id,snapshot_id,row_number,eik,lei,state) VALUES(?,?,?,?,?,?)",(bid,sid,j,eik,lei,"conflicting_lei" if len(counts[eik])>1 else "review_required"))
    return bid
def summary(c,bid):
    b=dict(c.execute("SELECT * FROM gleif_bg_batch WHERE id=?",(bid,)).fetchone())
    b["candidate_links"]=dict(c.execute("SELECT state,count(*) FROM identity_candidate WHERE batch_id=? GROUP BY state",(bid,)))
    b["matched_eik"]=c.execute("SELECT count(DISTINCT eik) FROM identity_candidate WHERE batch_id=?",(bid,)).fetchone()[0]
    b["distinct_identifiers"]=c.execute("SELECT count(*) FROM entity").fetchone()[0]
    b["reviewed_links"]=0
    return b
def save_raw(rawdir,name,data):
    p=rawdir/(name+"-"+digest(data)+".json");rawdir.mkdir(parents=True,exist_ok=True)
    if not p.exists():p.write_bytes(data)
    if p.read_bytes()!=data:raise ValueError("RAW_HASH")
    return p.name
def download(c,rawdir):
    auth=fetch(AUTH_URL);authority(auth);aname=save_raw(rawdir,"authority_RA000065",auth)
    pages=[];names=[];sig=None
    for i in range(1,41):
        data=fetch(url(i));sig,_,_=inspect_page(data,i,200,sig)
        pages.append(data);names.append(save_raw(rawdir,"gleif_BG_page",data))
        print("PAGE",i,"of",sig[2],flush=True)
        if i==sig[2]:break
        time.sleep(0.35)
    bid=ingest_batch(c,pages,auth)
    manifest={"batch":bid,"authority":aname,"pages":names,"size":200}
    (rawdir/("bg-batch-"+bid+".json")).write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return bid
def replay(c,manifest):
    m=json.loads(manifest.read_text(encoding="utf-8"));rawdir=manifest.parent
    def load(name):
        if not re.fullmatch(r"[a-zA-Z0-9_]+-[0-9a-f]{64}\.json",name):raise ValueError("RAW_NAME")
        data=(rawdir/name).read_bytes()
        if digest(data)!=name[-69:-5]:raise ValueError("RAW_HASH")
        return data
    pages=[load(n) for n in m["pages"]];auth=load(m["authority"])
    bid=digest(json.dumps([digest(auth),*[digest(b) for b in pages]],separators=(",",":")).encode())
    if bid!=m["batch"]:raise ValueError("BATCH_HASH")
    return ingest_batch(c,pages,auth,m["size"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--fetch",action="store_true");g.add_argument("--replay",type=Path)
    a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+INTERNATIONAL_SCHEMA+SCHEMA_X)
        bid=download(c,a.db.parent/"raw") if a.fetch else replay(c,a.replay)
        print(json.dumps(summary(c,bid),indent=2))
