"""Additive European schema bootstrap; no legacy migration and no external fetch."""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).parent
def init(c):
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript((ROOT/"schema.sql").read_text(encoding="utf-8"))
    c.executescript((ROOT/"europe_schema.sql").read_text(encoding="utf-8"))
    rows=json.loads((ROOT/"europe_countries.json").read_text(encoding="utf-8"))
    with c:
        c.executemany("INSERT INTO etbs_country(code,name,scope_note,code_scheme) VALUES(:code,:name,:scope_note,:code_scheme) ON CONFLICT(code) DO NOTHING",rows)
    return c.execute("SELECT COUNT(*) FROM etbs_country").fetchone()[0]
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",type=Path,required=True)
    a=p.parse_args()
    if not a.db.is_file():raise SystemExit("EXISTING_STAGING_DB_REQUIRED")
    with closing(sqlite3.connect(a.db)) as c:
        print("COUNTRY_SCOPE",init(c))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
        print("FOREIGN_KEY_VIOLATIONS",len(c.execute("PRAGMA foreign_key_check").fetchall()))
        print("EXISTING_ORGANIZATIONS",c.execute("SELECT count(*) FROM organization").fetchone()[0])
        print("EUROPE_VENUES",c.execute("SELECT count(*) FROM etbs_venue").fetchone()[0])
