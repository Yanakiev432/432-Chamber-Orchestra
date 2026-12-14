#!/usr/bin/env python3
"""Private aggregate-only Patreon sync. No member records, content or payments."""
import argparse, datetime as dt, fcntl, json, os, re, sqlite3, stat, tempfile, time
from pathlib import Path
from urllib import request, parse, error

ID = "332838"
URL = "https://www.patreon.com/432chamberorchestra"
BASE = "https://www.patreon.com/api/oauth2/"
KEYS = ("PATREON_CLIENT_ID", "PATREON_CLIENT_SECRET", "PATREON_ACCESS_TOKEN", "PATREON_REFRESH_TOKEN")
class Fault(Exception): pass
class HttpFault(Fault):
    def __init__(self, status): self.status=status; super().__init__(f"HTTP_{status}")
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None
def api(path, token=None, form=None):
    if path not in ("v2/campaigns", "token"): raise Fault("ENDPOINT")
    url=BASE+path
    if path == "v2/campaigns":
        url+="?"+parse.urlencode({"fields[campaign]":"patron_count,url,published_at,is_monthly"})
    headers={"Accept":"application/json","User-Agent":"432-campaign-sync/1.0"}
    if token: headers["Authorization"]="Bearer "+token
    body=parse.urlencode(form).encode() if form else None
    if body: headers["Content-Type"]="application/x-www-form-urlencoded"
    req=request.Request(url,data=body,headers=headers)
    opener=request.build_opener(NoRedirect())
    for attempt in range(3 if not form else 1):
        try:
            with opener.open(req,timeout=20) as res:
                raw=res.read(1000001)
                if len(raw)>1000000: raise Fault("RESPONSE_SIZE")
                return json.loads(raw)
        except error.HTTPError as ex:
            if not form and ex.code in (429,500,502,503,504) and attempt<2:
                retry=ex.headers.get("Retry-After","")
                time.sleep(min(60,int(retry)) if retry.isdigit() else 2**attempt); continue
            raise HttpFault(ex.code) from None
        except (OSError,ValueError): raise Fault("NETWORK_OR_JSON") from None
    raise Fault("RETRY_EXHAUSTED")
def check_private(p):
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise Fault("UNSAFE_CONFIG_MODE")
def load(p, require_refresh=True):
    check_private(p)
    vals={}
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"): continue
        key,sep,val=line.partition("=")
        if not sep or key not in KEYS or key in vals: raise Fault("CONFIG_FORMAT")
        val=val.strip().strip('"').strip("'")
        if not re.fullmatch(r"[A-Za-z0-9._~+/-]+={0,2}",val): raise Fault("CONFIG_VALUE")
        vals[key]=val
    required=set(KEYS) if require_refresh else {KEYS[0],KEYS[2]}
    if not required.issubset(vals): raise Fault("CONFIG_INCOMPLETE")
    return vals
def atomic(p, text):
    fd,tmp=tempfile.mkstemp(prefix=".tmp-",dir=p.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            os.fchmod(f.fileno(),0o600); f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p)
        dirfd=os.open(p.parent,os.O_RDONLY)
        try: os.fsync(dirfd)
        finally: os.close(dirfd)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def refresh(p, vals, call=api):
    data=call("token",form={"grant_type":"refresh_token","client_id":vals[KEYS[0]],"client_secret":vals[KEYS[1]],"refresh_token":vals[KEYS[3]]})
    if not isinstance(data,dict): raise Fault("REFRESH_RESPONSE")
    for k,j in ((KEYS[2],"access_token"),(KEYS[3],"refresh_token")):
        val=data.get(j)
        if not isinstance(val,str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+={0,2}",val): raise Fault("REFRESH_RESPONSE")
        vals[k]=val
    atomic(p,"".join(k+"="+vals[k]+"\n" for k in KEYS))
    return vals
def snapshot(data):
    items=data.get("data") if isinstance(data,dict) else None
    if not isinstance(items,list): raise Fault("CAMPAIGN_RESPONSE")
    matches=[x for x in items if isinstance(x,dict) and x.get("id")==ID and x.get("type")=="campaign"]
    if len(matches)!=1: raise Fault("CAMPAIGN_MISMATCH")
    a=matches[0].get("attributes")
    if not isinstance(a,dict) or a.get("url","").rstrip("/")!=URL or not a.get("published_at"): raise Fault("CAMPAIGN_MISMATCH")
    count=a.get("patron_count")
    if type(count) is not int or count<0: raise Fault("COUNT_INVALID")
    return {"schema_version":1,"campaign_id":ID,"campaign_url":URL,"patron_count":count,
            "published_at":a["published_at"],"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),
            "source":"patreon_api_v2","revenue_verified":False}
def store(state,s):
    db=state/"history.sqlite3"
    if db.exists(): check_private(db)
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE IF NOT EXISTS campaign_daily (campaign_id TEXT NOT NULL, day TEXT NOT NULL, observed_at TEXT NOT NULL, patron_count INTEGER NOT NULL CHECK(patron_count>=0), PRIMARY KEY(campaign_id,day))")
        con.execute("INSERT INTO campaign_daily VALUES (?,?,?,?) ON CONFLICT(campaign_id,day) DO UPDATE SET observed_at=excluded.observed_at,patron_count=excluded.patron_count WHERE excluded.observed_at>=campaign_daily.observed_at",
          (ID,s["observed_at"][:10],s["observed_at"],s["patron_count"]))
    os.chmod(db,0o600)
    atomic(state/"latest.json",json.dumps(s,sort_keys=True)+"\n")
def run(config,state,allow_refresh=False,call=api):
    os.umask(0o077)
    state.mkdir(mode=0o700,parents=True,exist_ok=True)
    st=state.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077: raise Fault("UNSAFE_STATE_MODE")
    with (state/"sync.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise Fault("LOCKED") from None
        vals=load(config,require_refresh=allow_refresh)
        try: data=call("v2/campaigns",token=vals[KEYS[2]])
        except HttpFault as ex:
            if ex.status!=401 or not allow_refresh: raise
            vals=refresh(config,vals,call)
            data=call("v2/campaigns",token=vals[KEYS[2]])
        s=snapshot(data); store(state,s); return s
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--config",type=Path,required=True)
    p.add_argument("--state",type=Path,required=True)
    p.add_argument("--allow-refresh",action="store_true")
    args=p.parse_args()
    try:
        s=run(args.config,args.state,args.allow_refresh)
        print(json.dumps({"status":"PASS","campaign_id":ID,"patron_count":s["patron_count"],"observed_at":s["observed_at"]}))
    except Fault as ex: print("PATREON_SYNC_FAIL "+str(ex)); raise SystemExit(1)
    except Exception: print("PATREON_SYNC_FAIL LOCAL_ERROR"); raise SystemExit(1)
