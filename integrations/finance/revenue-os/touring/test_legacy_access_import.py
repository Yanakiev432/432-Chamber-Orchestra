import json,sqlite3,unittest
from legacy_access_import import validate,project,canonical,sha,CITY,VENUE,AGENCY
from international_bootstrap import init
def table(n,rows):
    return {"name":n,"fields":[{"name":k,"type":"fixture","provider_type":"fixture"} for k in rows[0]],"row_count":len(rows),"rows":rows}
def fixture():
    return {"format":"432-access-logical-export/1","source_file":"fixture.accdb","source_sha256":"a"*64,"extracted_utc":"2026-12-14","relationships":[],"tables":[
      table(CITY,[{"StadtID":5,"Ortsname":"München"}]),
      table(VENUE,[{"KuSID":7,"Kirchesname":"Fixture","Bundesland":"Bayern","OrtID":5,"Addresse":None,"Konfession":None,"Bild1":{"kind":"binary_reference","length":99,"sha256":"b"*64}}]),
      table(AGENCY,[{"ID":1,"Agency Name":"Fixture","Country":"Germany","City":None,"contacted":True,"Responded":False}])]}
class LegacyTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
    def tearDown(self):self.c.close()
    def parse(self,d):
        raw=canonical(d).encode();h=sha(raw);return (*validate(raw,h),h)
    def test_import_idempotent(self):
        d,t,h=self.parse(fixture());self.assertEqual(project(self.c,d,t,h)["rows"],3)
        self.assertEqual(project(self.c,d,t,h)["status"],"already_imported")
        self.assertEqual(self.c.execute("SELECT locality_label,evidence_state,capacity FROM etbs_venue").fetchone(),("München","legacy_unverified",None))
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM organization").fetchone()[0],0)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM itbs_access_row").fetchone()[0],3)
    def test_hash_rejected(self):
        with self.assertRaises(ValueError):validate(b"{}","0"*64)
    def test_row_count(self):
        d=fixture();d["tables"][0]["row_count"]=2
        with self.assertRaises(ValueError):self.parse(d)
    def test_relation_schema(self):
        d=fixture();d["relationships"]=[{"primary_table":CITY,"primary_column":"missing","foreign_table":VENUE,"foreign_column":"OrtID"}]
        with self.assertRaises(ValueError):self.parse(d)
    def test_rollback_bad_city(self):
        d=fixture();d["tables"][1]["rows"][0]["OrtID"]=999
        d,t,h=self.parse(d)
        with self.assertRaises(KeyError):project(self.c,d,t,h)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM itbs_access_archive").fetchone()[0],0)
    def test_numeric_fallback_requires_review(self):
        d=fixture();d["tables"][1]["rows"][0]["Bild1"]={"kind":"provider_numeric_text_fallback","value":"1","requires_review":False}
        with self.assertRaises(ValueError):self.parse(d)
    def test_country_not_guessed(self):
        d=fixture();d["tables"][1]["rows"][0]["Bundesland"]="Unknown"
        d,t,h=self.parse(d)
        with self.assertRaises(ValueError):project(self.c,d,t,h)
if __name__=="__main__":unittest.main()
