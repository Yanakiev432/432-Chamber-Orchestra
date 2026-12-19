"""Additive festival geographic footprint; the old country field is a registry anchor."""
import argparse,json,sqlite3
from pathlib import Path
from contextlib import closing
DDL="""
CREATE TABLE IF NOT EXISTS itbs_festival_country_evidence(
 festival_id TEXT NOT NULL REFERENCES itbs_festival(id),
 country_code TEXT NOT NULL REFERENCES etbs_country(code),
 role TEXT NOT NULL CHECK(role IN ('registry_anchor','programme_country','historical_scope_report')),
 evidence_state TEXT NOT NULL CHECK(evidence_state IN ('registry_only','public_documented','owner_reported')),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 note TEXT NOT NULL, period_label TEXT,
 PRIMARY KEY(festival_id,country_code,role,source_id),
 CHECK((role='registry_anchor' AND evidence_state='registry_only') OR
 (role='programme_country' AND evidence_state='public_documented') OR
 (role='historical_scope_report' AND evidence_state='owner_reported'))
);
CREATE TABLE IF NOT EXISTS itbs_festival_partner(
 festival_id TEXT NOT NULL REFERENCES itbs_festival(id),
 organization_id TEXT NOT NULL REFERENCES organization(id),
 role TEXT NOT NULL, source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(festival_id,organization_id,role,source_id)
);
CREATE VIEW IF NOT EXISTS itbs_festival_country_scope AS
 SELECT festival_id,country_code,
 max(evidence_state='public_documented') AS documented_programme,
 max(evidence_state='owner_reported') AS historical_report,
 max(evidence_state='registry_only') AS registry_anchor
 FROM itbs_festival_country_evidence GROUP BY festival_id,country_code;
"""
PUBLIC=[
 ("mosel","DE","https://www.moselmusikfestival.de/","Current festival programme in German Moselle region","current"),
 ("mosel","LU","https://leader.lu/en/project/citizens-organise-a-cross-border-moselle-music-festival/","German-Luxembourg programme partnership; 2027 planning","2026–2027"),
]
def init(c,private_reports=()):
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(DDL)
    with c:
        c.execute("""INSERT OR IGNORE INTO itbs_festival_country_evidence
          SELECT id,country_code,'registry_anchor','registry_only',source_id,
          'Existing registry country; not exhaustive festival footprint',NULL FROM itbs_festival""")
        for fid,code,url,note,period in PUBLIC:
            if not c.execute("SELECT 1 FROM itbs_festival WHERE id=?",(fid,)).fetchone():continue
            sid="festival-scope:"+fid+":"+code+":20261215"
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"public_programme_reference",url,"2026-12-15","link_reference"))
            c.execute("INSERT OR IGNORE INTO itbs_festival_country_evidence VALUES(?,?,?,?,?,?,?)",(fid,code,"programme_country","public_documented",sid,note,period))
        for r in private_reports:
            sid=r["source_id"]
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"owner_historical_report","private owner account",r["observed_at"],"private_owner_report"))
            c.execute("INSERT OR IGNORE INTO itbs_festival_country_evidence VALUES(?,?,?,?,?,?,?)",(r["festival_id"],r["country_code"],"historical_scope_report","owner_reported",sid,r["note"],r["period"]))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return [dict(zip(("festival_id","country_code","documented_programme","historical_report","registry_anchor"),x)) for x in c.execute("SELECT * FROM itbs_festival_country_scope WHERE festival_id='mosel' ORDER BY country_code")]
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--private-reports",type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        print(json.dumps(init(c,json.loads(a.private_reports.read_text(encoding="utf-8")) if a.private_reports else ()),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
