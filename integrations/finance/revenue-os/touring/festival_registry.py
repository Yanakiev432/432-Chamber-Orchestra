"""Additive festival/series registry. No outreach; dates and offers are separate."""
import argparse, json, sqlite3
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).parent
def init(c,rows):
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript((ROOT/"festival_schema.sql").read_text(encoding="utf-8"))
    with c:
        for r in rows:
            sid="festival:"+r["id"]+":"+r["observed_at"]
            c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?)",(sid,"public_programme_reference",r["evidence"],r["observed_at"],"link_reference"))
            org=r.get("organization_id")
            if org and not c.execute("SELECT 1 FROM organization WHERE id=?",(org,)).fetchone():org=None
            c.execute("""INSERT INTO itbs_festival(id,name,country_code,locality,kind,artistic_fit,organization_id,website,source_id,profile_note)
            VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,source_id=excluded.source_id,profile_note=excluded.profile_note,organization_id=coalesce(excluded.organization_id,itbs_festival.organization_id)""",
            (r["id"],r["name"],r["country_code"],r["locality"],r["kind"],r["artistic_fit"],org,r["website"],sid,r["profile_note"]))
            if r.get("genre"):
                c.execute("INSERT INTO itbs_festival_genre VALUES(?,?,?) ON CONFLICT(festival_id,genre) DO UPDATE SET source_id=excluded.source_id",(r["id"],r["genre"],sid))
            if r.get("artistic_director") or r.get("booking_channel"):
                c.execute("UPDATE itbs_festival SET artistic_director=coalesce(?,artistic_director),booking_channel=coalesce(?,booking_channel) WHERE id=?",(r.get("artistic_director"),r.get("booking_channel"),r["id"]))
            if r.get("approach"):
                c.execute("""INSERT INTO itbs_festival_approach(festival_id,research_hypothesis,source_id) VALUES(?,?,?)
                ON CONFLICT(festival_id) DO UPDATE SET research_hypothesis=excluded.research_hypothesis,source_id=excluded.source_id
                WHERE itbs_festival_approach.state='draft'""",(r["id"],r["approach"],sid))
            if r["year"]:
                eid=str(r["year"])
                c.execute("""INSERT INTO itbs_festival_edition(festival_id,edition_key,year,starts,ends,programme_url,source_id) VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(festival_id,edition_key) DO UPDATE SET starts=excluded.starts,ends=excluded.ends,programme_url=excluded.programme_url,source_id=excluded.source_id""",(r["id"],eid,r["year"],r["starts"],r["ends"],r["programme_url"],sid))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return {"festivals":c.execute("SELECT count(*) FROM itbs_festival WHERE kind='festival'").fetchone()[0],"series":c.execute("SELECT count(*) FROM itbs_festival WHERE kind='concert_series'").fetchone()[0],"editions":c.execute("SELECT count(*) FROM itbs_festival_edition").fetchone()[0],"known_deadlines":c.execute("SELECT count(*) FROM itbs_festival_edition WHERE application_deadline IS NOT NULL").fetchone()[0],"contracted":c.execute("SELECT count(*) FROM itbs_festival_offer WHERE state='contracted'").fetchone()[0]}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        print(json.dumps(init(c,json.loads((ROOT/"festival_seed.json").read_text(encoding="utf-8"))),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
