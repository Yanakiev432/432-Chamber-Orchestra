"""International extension of existing ETBS staging. Research does not authorize travel."""
import json,sqlite3,argparse
from pathlib import Path
from contextlib import closing
from europe_bootstrap import init as init_europe
ROOT=Path(__file__).parent
GATES=("official_travel_review","legal_payment_review","signed_contract","guaranteed_financing","transport_return","accommodation","insurance","work_entry_permissions","emergency_fund")
def init(c):
    init_europe(c)
    c.executescript((ROOT/"international_schema.sql").read_text(encoding="utf-8"))
    rows=json.loads((ROOT/"international_markets.json").read_text(encoding="utf-8"))
    with c:
        c.executemany("INSERT INTO etbs_country(code,name,scope_note,code_scheme) VALUES(:code,:name,:scope_note,:code_scheme) ON CONFLICT(code) DO UPDATE SET scope_note=excluded.scope_note",rows)
        c.executemany("INSERT INTO itbs_market_profile(country_code,region,priority,policy,scope_note) VALUES(:code,:region,:priority,:policy,:scope_note) ON CONFLICT(country_code) DO UPDATE SET region=excluded.region,priority=excluded.priority,policy=excluded.policy,scope_note=excluded.scope_note",rows)
        c.execute("INSERT OR IGNORE INTO etbs_source(id,source_kind,locator,observed_at,edition,license_status) VALUES('mfa-bg-ru-20261214','official_travel_advisory','https://www.mfa.bg/bg/embassyinfo/russia','2026-12-14','updated 2026-11-12','link_reference')")
        c.execute("INSERT OR IGNORE INTO itbs_advisory_snapshot VALUES('RU','mfa-bg-ru-20261214',4,'Avoid travel except urgent necessity; historical snapshot, recheck before any decision')")
    return c.execute("SELECT COUNT(*) FROM itbs_market_profile").fetchone()[0]
def travel_gate(c,tour,country,as_of):
    profile=c.execute("SELECT policy FROM itbs_market_profile WHERE country_code=?",(country,)).fetchone()
    if not profile:return {"ready":False,"reason":"UNKNOWN_MARKET"}
    if profile[0]=="research_hold":return {"ready":False,"reason":"RESEARCH_HOLD"}
    # All international departures require positive evidence; profile policy is not permission.
    rows=dict(c.execute("SELECT gate,state FROM itbs_gate_evidence WHERE tour_id=? AND country_code=? AND state='verified' AND reviewed_at<=? AND expires_at>=?",(tour,country,as_of,as_of)))
    missing=[x for x in GATES if rows.get(x)!="verified"]
    return {"ready":False,"evidence_complete":not missing,"reason":"OWNER_AND_CURRENT_LEGAL_REVIEW_REQUIRED" if not missing else "MISSING_EVIDENCE","missing":missing}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("EXISTING_DB_REQUIRED")
    with closing(sqlite3.connect(a.db)) as c:
        print("MARKET_PROFILES",init(c))
        print("REGIONS",c.execute("SELECT region,count(*) FROM itbs_market_profile GROUP BY region ORDER BY region").fetchall())
        print("ORGANIZATIONS",c.execute("SELECT count(*) FROM organization").fetchone()[0])
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
        print("FK_VIOLATIONS",len(c.execute("PRAGMA foreign_key_check").fetchall()))
        print("RUSSIA_GATE",travel_gate(c,"not-booked","RU","2026-12-14"))
