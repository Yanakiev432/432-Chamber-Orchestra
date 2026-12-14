"""Link individually researched Berlin promoter leads to a verified ALKIS snapshot.
No automated outreach, no invented fees, no claim of district-wide coverage."""
import argparse,hashlib,json,re,sqlite3
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).parent
DDL="""
CREATE TABLE IF NOT EXISTS itbs_research_lead (
 geo_unit_id TEXT NOT NULL, category TEXT NOT NULL,
 opportunity_id TEXT NOT NULL REFERENCES opportunity(id),
 source_id TEXT NOT NULL REFERENCES etbs_source(id),
 PRIMARY KEY(geo_unit_id,category,opportunity_id),
 FOREIGN KEY(geo_unit_id,category) REFERENCES itbs_research_cell(geo_unit_id,category)
);
"""
def load(c,seed,links,snapshot):
    if not re.fullmatch(r"[a-f0-9]{64}",snapshot):raise ValueError("SNAPSHOT_INVALID")
    orgs={x["id"]:x for x in seed["organizations"]}
    opps={x["id"]:x for x in seed["opportunities"]}
    prefix="berlin-alkis:"+snapshot+":"
    ids=set(); districts=set()
    for x in links:
        oid=x["opportunity_id"]; org=orgs[x["organization_id"]]; opp=opps[oid]
        if oid in ids or opp["organization_id"]!=org["id"] or org["country"]!="DE" or opp["country"]!="DE" or x["source_url"]!=opp["evidence_url"] or not x["source_url"].startswith("https://") or x["category"]!="local_promoters":raise ValueError("LINK_INVALID")
        ids.add(oid); districts.add(x["district_code"])
        if not c.execute("SELECT 1 FROM itbs_research_cell WHERE geo_unit_id=? AND category=?",(prefix+x["district_code"],x["category"])).fetchone():raise ValueError("MISSING_DISTRICT")
    if len(districts)!=12:raise ValueError("DISTRICT_BATCH_INCOMPLETE")
    c.executescript(DDL)
    with c:
        for x in links:
            org=orgs[x["organization_id"]];opp=opps[x["opportunity_id"]]
            c.execute("INSERT INTO organization(id,name,role,country,locality,official_url) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",tuple(org[k] for k in ("id","name","role","country","locality","official_url")))
            c.execute("""INSERT INTO opportunity(id,organization_id,venue_label,country,locality,application_url,evidence_url,observed_date,evidence_level,qualification,fee_eur,fee_direction,contact_channel) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",tuple(opp.get(k) for k in ("id","organization_id","venue_label","country","locality","application_url","evidence_url","observed_date","evidence_level","qualification","fee_eur","fee_direction","contact_channel")))
            if c.execute("SELECT organization_id FROM opportunity WHERE id=?",(opp["id"],)).fetchone()[0]!=org["id"]:raise ValueError("OPPORTUNITY_ID_CONFLICT")
            c.execute("INSERT INTO artistic_profile(opportunity_id,artistic_fit,admission_model,evidence_url,observed_date) VALUES(?,?,?,?,?) ON CONFLICT(opportunity_id) DO NOTHING",(opp["id"],opp["artistic_fit"],opp["admission_model"],opp["evidence_url"],opp["observed_date"]))
            sid="berlin-promoter:"+hashlib.sha256((x["source_url"]+"\n"+x["observed_at"]).encode()).hexdigest()
            c.execute("INSERT INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(sid,"public_official_research",x["source_url"],x["observed_at"],"link_reference"))
            gid=prefix+x["district_code"]
            c.execute("INSERT INTO itbs_research_lead VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(gid,x["category"],opp["id"],sid))
            c.execute("UPDATE itbs_research_cell SET state='in_review' WHERE geo_unit_id=? AND category=? AND state='pending'",(gid,x["category"]))
        if c.execute("PRAGMA foreign_key_check").fetchall():raise ValueError("FK_VIOLATIONS")
    return {"linked_leads":c.execute("SELECT count(*) FROM itbs_research_lead WHERE geo_unit_id LIKE ?",(prefix+"%",)).fetchone()[0],"districts":len(districts),"organizations":c.execute("SELECT count(*) FROM organization").fetchone()[0],"coverage":dict(c.execute("SELECT state,count(*) FROM itbs_research_cell WHERE geo_unit_id LIKE ? GROUP BY state",(prefix+"%",)))}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",required=True,type=Path);p.add_argument("--snapshot",required=True);a=p.parse_args()
    if not a.db.is_file():raise SystemExit("DB_MISSING")
    with closing(sqlite3.connect(a.db)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        print(json.dumps(load(c,json.loads((ROOT/"seed.json").read_text()),json.loads((ROOT/"berlin_lead_links.json").read_text()),a.snapshot),ensure_ascii=False))
        print("INTEGRITY",c.execute("PRAGMA integrity_check").fetchone()[0])
