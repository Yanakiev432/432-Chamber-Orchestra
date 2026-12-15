"""Associate original link index with imported source rows, without a network request."""
import argparse,json,re
from pathlib import Path
from urllib.parse import urlparse
from contextlib import closing
from registry import connect,SCHEMA,load,begin_snapshot,txt
RECOVERY_SCHEMA="""
CREATE TABLE IF NOT EXISTS source_link(
 link_snapshot_id TEXT NOT NULL REFERENCES snapshot(id),
 bg_snapshot_id TEXT NOT NULL, bg_row_number INTEGER NOT NULL,
 input_id TEXT NOT NULL, input_eik TEXT, source_url TEXT NOT NULL,
 PRIMARY KEY(link_snapshot_id,input_id),
 FOREIGN KEY(bg_snapshot_id,bg_row_number) REFERENCES observation(snapshot_id,row_number));
"""
def import_links(c,bg_path,link_path):
    bg_sha,bg_cols,bg_rows=load(bg_path);link_sha,link_cols,link_rows=load(link_path)
    if not {'input_id','input_eik','status'}<=bg_cols or not {'ID','EIK','URL'}<=link_cols:raise ValueError("LINK_HEADER")
    bg_sid="bgindustrymap:"+bg_sha
    expected={r['input_id'].strip():(i,r['input_eik'].strip(),r['status']) for i,r in enumerate(bg_rows,1)}
    if len(expected)!=len(bg_rows) or '' in expected:raise ValueError("BG_INPUT_ID")
    if len(link_rows)!=len(expected):raise ValueError("LINK_COUNT")
    seen=set()
    with c:
        sid,new=begin_snapshot(c,"bgindustrymap_links",link_sha,len(link_rows))
        if not new:
            if c.execute("SELECT count(*) FROM source_link WHERE link_snapshot_id=? AND bg_snapshot_id=?",(sid,bg_sid)).fetchone()[0]!=len(link_rows):raise ValueError("LINK_REPLAY_SCOPE")
            return sid
        for r in link_rows:
            i,e=r['ID'].strip(),r['EIK'].strip();u=r['URL'].strip();p=urlparse(u)
            if i in seen or i not in expected:raise ValueError("LINK_IDENTITY")
            original=expected[i][1]
            if e!=original and not(expected[i][2]=='ERR' and re.fullmatch(r'[0-9]+',original) and re.fullmatch(r'[0-9]+',e) and e.lstrip('0')==original.lstrip('0') and len(e)>len(original)):
                raise ValueError("LINK_IDENTITY")
            if p.scheme!='https' or p.hostname not in ('bgindustrymap.com','www.bgindustrymap.com') or p.username or p.password or p.query or p.fragment or not re.fullmatch(r"/(?:bg|en)/companies/[0-9]+/[0-9]+/?",p.path):raise ValueError("LINK_URL")
            if p.path.rstrip('/').split('/')[-2:]!=[e,i]:raise ValueError("LINK_PATH_IDENTITY")
            seen.add(i);c.execute("INSERT INTO source_link VALUES(?,?,?,?,?,?)",(sid,bg_sid,expected[i][0],i,txt(e,100),u))
    return sid
def summary_links(c):
    return dict(c.execute("SELECT o.state,count(*) FROM source_link l JOIN observation o ON l.bg_snapshot_id=o.snapshot_id AND l.bg_row_number=o.row_number GROUP BY o.state"))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);p.add_argument('--bg',type=Path,required=True);p.add_argument('--links',type=Path,required=True);a=p.parse_args()
    with closing(connect(a.db)) as c:
        c.executescript(SCHEMA+RECOVERY_SCHEMA);s=import_links(c,a.bg,a.links);print(json.dumps({"snapshot_id":s,"linked":summary_links(c)},ensure_ascii=True))
