"""Bounded public registry probes. These produce discovery candidates, not sponsors."""
import argparse,hashlib,json,re,urllib.parse,urllib.request
from pathlib import Path
from contextlib import closing
from registry import connect,SCHEMA,begin_snapshot,summary,txt

INTERNATIONAL_SCHEMA="""
CREATE TABLE IF NOT EXISTS international_detail(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), row_number INTEGER NOT NULL,
 jurisdiction TEXT NOT NULL, scheme TEXT NOT NULL, identifier TEXT NOT NULL,
 name TEXT NOT NULL, country TEXT NOT NULL, local_jurisdiction TEXT, local_registry TEXT,
 local_identifier TEXT, entity_status TEXT, registry_status TEXT, source_as_of TEXT, source_url TEXT NOT NULL,
 PRIMARY KEY(snapshot_id,row_number),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES entity(jurisdiction,scheme,identifier));
"""
def valid_lei(s):
    if not re.fullmatch(r"[A-Z0-9]{18}[0-9]{2}",s or ""):return False
    return int(''.join(str(ord(x)-55) if x.isalpha() else x for x in s))%97==1
def gleif_url(country,limit):
    if not re.fullmatch(r"[A-Z]{2}",country) or type(limit) is not int or not 1<=limit<=25:raise ValueError("BOUNDS")
    return "https://api.gleif.org/api/v1/lei-records?"+urllib.parse.urlencode({"filter[entity.legalAddress.country]":country,"page[size]":limit})
def propublica_url():
    return "https://projects.propublica.org/nonprofits/api/v2/search.json?"+urllib.parse.urlencode({"q":"arts foundation","c_code":"3","page":0})
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def fetch(url):
    # No caller-supplied URL in CLI, no credentials, no retry.
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"432-GFI-research/0.1"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
        data=res.read(2000001)
        if len(data)>2000000:raise ValueError("RESPONSE_TOO_LARGE")
    return data
def parse_gleif(data,country,limit):
    d=json.loads(data); rows=d['data']; asof=d['meta']['goldenCopy']['publishDate']
    if not isinstance(rows,list) or len(rows)>limit:raise ValueError("PAGE_LIMIT")
    result=[]
    for r in rows:
        a=r['attributes']; e=a['entity']; lei=a['lei']; name=e['legalName']['name']
        if not valid_lei(lei) or r['id']!=lei or e['legalAddress']['country']!=country or not name:raise ValueError("LEI_IDENTITY")
        # No natural-person/sole proprietor rows. No street addresses or contacts.
        if e.get('category')=='SOLE_PROPRIETOR':continue
        result.append(("GLOBAL","LEI",lei,txt(name),country,txt(e.get('jurisdiction')),
            txt((e.get('registeredAt') or {}).get('id')),txt(e.get('registeredAs')),
            txt(e.get('status')),txt(a['registration'].get('status')),asof,"https://api.gleif.org/api/v1/lei-records/"+lei))
    return len(rows),result
def parse_propublica(data):
    d=json.loads(data);rows=d['organizations']
    if not isinstance(rows,list) or len(rows)>25:raise ValueError("PAGE_LIMIT")
    result=[]
    for r in rows:
        ein=str(r['ein']).zfill(9) if type(r['ein']) is int and r['ein']>0 else str(r['ein'])
        if not re.fullmatch(r"[0-9]{9}",ein) or not r.get('name'):raise ValueError("EIN_IDENTITY")
        if r.get('subseccd')!=3:continue
        result.append(("US","EIN",ein,txt(r['name']),"US",txt(r.get('state')),None,None,None,"reported_501c3",None,
            "https://projects.propublica.org/nonprofits/organizations/"+ein))
    return len(rows),result
def ingest(c,source,data,parsed):
    n,rows=parsed;sha=hashlib.sha256(data).hexdigest()
    with c:
        sid,new=begin_snapshot(c,source,sha,n)
        if not new:return sid
        for i,r in enumerate(rows,1):
            c.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?)",r[:3])
            c.execute("INSERT INTO international_detail VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(sid,i,*r))
    return sid
def run(c,rawdir,kind,country=None,limit=10):
    if kind=='gleif':
        url=gleif_url(country,limit);data=fetch(url);parsed=parse_gleif(data,country,limit);source="gleif_"+country
    elif kind=='propublica':
        url=propublica_url();data=fetch(url);parsed=parse_propublica(data);source="propublica_arts"
    else:raise ValueError("SOURCE")
    sha=hashlib.sha256(data).hexdigest();rawdir.mkdir(parents=True,exist_ok=True)
    p=rawdir/(source+"-"+sha+".json")
    if not p.exists():p.write_bytes(data)
    if p.read_bytes()!=data:raise ValueError("RAW_HASH")
    sid=ingest(c,source,data,parsed)
    return {"source":source,"url":url,"received":parsed[0],"candidate_rows":len(parsed[1]),"snapshot_id":sid}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True)
    p.add_argument('--country',action='append',default=[]);p.add_argument('--limit',type=int,default=10)
    p.add_argument('--propublica',action='store_true');a=p.parse_args()
    if len(a.country)>8:raise SystemExit("COUNTRY_LIMIT")
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+INTERNATIONAL_SCHEMA)
        for country in a.country:
            try:print(json.dumps(run(c,a.db.parent/'raw','gleif',country,a.limit),ensure_ascii=True))
            except Exception as e:print(json.dumps({"source":"gleif_"+country,"status":"blocked","error":type(e).__name__}))
        if a.propublica:
            try:print(json.dumps(run(c,a.db.parent/'raw','propublica'),ensure_ascii=True))
            except Exception as e:print(json.dumps({"source":"propublica_arts","status":"blocked","error":type(e).__name__}))
        print(json.dumps({"global_rows":dict(c.execute("SELECT country,count(*) FROM international_detail GROUP BY country")),"summary":summary(c)},ensure_ascii=True))
if __name__=='__main__':main()
