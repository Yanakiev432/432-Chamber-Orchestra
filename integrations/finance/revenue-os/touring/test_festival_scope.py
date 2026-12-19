import json,sqlite3,unittest
from contextlib import closing
from international_bootstrap import init
from festival_registry import init as festivals,ROOT
from festival_scope import init as scope
class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        festivals(self.c,json.loads((ROOT/"festival_seed.json").read_text()))
    def tearDown(self):self.c.close()
    def test_crossborder_single_identity(self):
        for _ in range(2):r=scope(self.c)
        self.assertEqual([(x["country_code"],x["documented_programme"]) for x in r],[("DE",1),("LU",1)])
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_festival WHERE id='mosel'").fetchone()[0],1)
    def test_historical_not_verified(self):
        r=scope(self.c,[dict(source_id="fixture",observed_at="2026-12-15",festival_id="mosel",country_code="FR",note="synthetic unconfirmed",period="2011")])
        fr=next(x for x in r if x["country_code"]=="FR")
        self.assertEqual((fr["documented_programme"],fr["historical_report"]),(0,1))
    def test_anchor_not_coverage(self):
        scope(self.c)
        self.assertEqual(self.c.execute("SELECT documented_programme,registry_anchor FROM itbs_festival_country_scope WHERE festival_id='bregenz'").fetchone(),(0,1))
    def test_invalid_claim_rejected(self):
        scope(self.c)
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("INSERT INTO itbs_festival_country_evidence SELECT festival_id,'FR','programme_country','owner_reported',source_id,'bad',NULL FROM itbs_festival_country_evidence WHERE festival_id='mosel' LIMIT 1")
if __name__=="__main__":unittest.main()
