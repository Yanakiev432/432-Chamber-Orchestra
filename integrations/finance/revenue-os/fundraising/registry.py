"""Private GFI staging, no network, no outreach. Python standard library."""
import argparse,csv,hashlib,io,json,re,sqlite3
from pathlib import Path
from datetime import datetime,timezone
from decimal import Decimal,InvalidOperation
from contextlib import closing

SCHEMA="""
CREATE TABLE IF NOT EXISTS snapshot(
 id TEXT PRIMARY KEY, source TEXT NOT NULL, sha256 TEXT NOT NULL,
 imported_at TEXT NOT NULL, row_count INTEGER NOT NULL,
 UNIQUE(source,sha256));
CREATE TABLE IF NOT EXISTS entity(
 jurisdiction TEXT NOT NULL, scheme TEXT NOT NULL, identifier TEXT NOT NULL,
 PRIMARY KEY(jurisdiction,scheme,identifier));
CREATE TABLE IF NOT EXISTS observation(
 snapshot_id TEXT NOT NULL REFERENCES snapshot(id), row_number INTEGER NOT NULL,
 jurisdiction TEXT, scheme TEXT, identifier TEXT, raw_identifier TEXT,
 name TEXT, sector TEXT, city TEXT, source_updated TEXT, revenue_raw TEXT,
 profit_raw TEXT, employees INTEGER, financial_period TEXT, currency TEXT,
 state TEXT NOT NULL CHECK(state IN ('candidate','invalid_identifier','source_error','missing_name')),
 reason TEXT, PRIMARY KEY(snapshot_id,row_number),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES entity(jurisdiction,scheme,identifier));
CREATE INDEX IF NOT EXISTS observation_entity ON observation(jurisdiction,scheme,identifier);
CREATE TABLE IF NOT EXISTS legacy_rank(
 snapshot_id TEXT REFERENCES snapshot(id), row_number INTEGER, list_kind TEXT NOT NULL,
 raw_identifier TEXT, identifier TEXT, rank INTEGER, state TEXT NOT NULL,
 PRIMARY KEY(snapshot_id,row_number));
CREATE TABLE IF NOT EXISTS funding_evidence(
 id TEXT PRIMARY KEY, jurisdiction TEXT NOT NULL, scheme TEXT NOT NULL, identifier TEXT NOT NULL,
 source_url TEXT NOT NULL, observed_at TEXT NOT NULL, claim_type TEXT NOT NULL,
 claim TEXT NOT NULL, review_state TEXT NOT NULL CHECK(review_state IN ('unreviewed','verified','rejected')),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES entity(jurisdiction,scheme,identifier));
CREATE TABLE IF NOT EXISTS opportunity(
 id TEXT PRIMARY KEY, jurisdiction TEXT NOT NULL, scheme TEXT NOT NULL, identifier TEXT NOT NULL,
 kind TEXT NOT NULL, source_url TEXT NOT NULL, observed_at TEXT NOT NULL,
 deadline TEXT, currency TEXT, amount TEXT, eligibility TEXT NOT NULL
 CHECK(eligibility IN ('unknown','ineligible','verified')), status TEXT NOT NULL
 CHECK(status IN ('research','qualified','closed')),
 FOREIGN KEY(jurisdiction,scheme,identifier) REFERENCES entity(jurisdiction,scheme,identifier),
 CHECK(status!='qualified' OR eligibility='verified'));
"""
def bg_eik(s):
    if not re.fullmatch(r"[0-9]{9}",s or ""): return False
    digits=list(map(int,s)); a=sum(x*w for x,w in zip(digits[:8],range(1,9)))%11
    if a==10: a=sum(x*w for x,w in zip(digits[:8],range(3,11)))%11
    return digits[-1]==(0 if a==10 else a)
def money(s):
    if not re.fullmatch(r"-?\d{1,20}(?:\.\d{1,6})?",s or ""): return None
    try: return str(Decimal(s))
    except InvalidOperation: return None
def integer(s):
    return int(s) if re.fullmatch(r"[0-9]{1,9}",s or "") else None
def txt(s,n=500):
    return (s or "").strip()[:n] or None
def connect(db):
    c=sqlite3.connect(db); c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON");return c
def load(path):
    data=Path(path).read_bytes()
    if len(data)>100_000_000: raise ValueError("FILE_TOO_LARGE")
    reader=csv.DictReader(io.StringIO(data.decode("utf-8-sig"),newline=""))
    if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames): raise ValueError("CSV_HEADER")
    rows=list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows): raise ValueError("CSV_ROW_WIDTH")
    return hashlib.sha256(data).hexdigest(),set(reader.fieldnames),rows
def begin_snapshot(c,source,sha,n):
    sid=source+":"+sha
    if c.execute("SELECT 1 FROM snapshot WHERE id=?",(sid,)).fetchone(): return sid,False
    c.execute("INSERT INTO snapshot VALUES(?,?,?,?,?)",(sid,source,sha,datetime.now(timezone.utc).isoformat(),n))
    return sid,True
def import_bg(c,path):
    sha,fields,rows=load(path)
    if not {'status','eik','name_bg','revenue','profit','employees_count','updated_at'}<=fields: raise ValueError("BG_HEADER")
    with c:
        sid,new=begin_snapshot(c,"bgindustrymap",sha,len(rows))
        if not new:return sid
        for i,r in enumerate(rows,1):
            raw=(r['eik'] or '').strip(); name=txt(r['name_bg'] or r.get('name') or r.get('name_en'))
            state,reason='candidate',None
            if r['status']!='OK': state,reason='source_error','upstream_status'
            elif not bg_eik(raw): state,reason='invalid_identifier','requires_official_identity_review'
            elif not name: state,reason='missing_name','missing_legal_name'
            key=('BG','EIK',raw) if state=='candidate' else (None,None,None)
            if state=='candidate': c.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?)",key)
            c.execute("INSERT INTO observation VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (sid,i,*key,txt(raw or r.get('input_eik'),100),name,txt(r.get('activity_name_bg')),txt(r.get('city_bg')),txt(r['updated_at'],100),
                       money(r['revenue']),money(r['profit']),integer(r['employees_count']),None,None,state,reason))
    return sid
def import_rank(c,path,kind):
    if kind not in ('top250','batch50'): raise ValueError("RANK_KIND")
    sha,fields,rows=load(path)
    if not {'eik','pr_rank'}<=fields: raise ValueError("RANK_HEADER")
    with c:
        sid,new=begin_snapshot(c,'legacy_'+kind,sha,len(rows))
        if not new:return sid
        for i,r in enumerate(rows,1):
            e=(r['eik'] or '').strip()
            matched=bg_eik(e) and c.execute("SELECT 1 FROM entity WHERE jurisdiction='BG' AND scheme='EIK' AND identifier=?",(e,)).fetchone()
            c.execute("INSERT INTO legacy_rank VALUES(?,?,?,?,?,?,?)",(sid,i,kind,txt(e,100),e if matched else None,integer(r['pr_rank']),'historical_matched' if matched else 'unmatched'))
    return sid
def summary(c):
    return {"entities":c.execute("SELECT count(*) FROM entity").fetchone()[0],
        "observations":dict(c.execute("SELECT state,count(*) FROM observation GROUP BY state")),
        "legacy_ranks":{k+":"+s:n for k,s,n in c.execute("SELECT list_kind,state,count(*) FROM legacy_rank GROUP BY list_kind,state")},
        "snapshots":[dict(r) for r in c.execute("SELECT source,sha256,row_count FROM snapshot ORDER BY source,sha256")],
        "qualified_opportunities":c.execute("SELECT count(*) FROM opportunity WHERE status='qualified'").fetchone()[0],
        "integrity":c.execute("PRAGMA integrity_check").fetchone()[0],
        "foreign_key_violations":len(c.execute("PRAGMA foreign_key_check").fetchall())}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True)
    p.add_argument('--bg',type=Path);p.add_argument('--top250',type=Path);p.add_argument('--batch50',type=Path)
    a=p.parse_args()
    a.db.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA)
        if a.bg: import_bg(c,a.bg)
        if a.top250: import_rank(c,a.top250,'top250')
        if a.batch50: import_rank(c,a.batch50,'batch50')
        print(json.dumps(summary(c),ensure_ascii=True,indent=2))
if __name__=='__main__':main()
