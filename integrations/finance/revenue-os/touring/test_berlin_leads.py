import json,sqlite3,unittest
from international_bootstrap import init
from berlin_alkis import load as geography
from test_berlin_alkis import fixture
from berlin_leads import load,ROOT
class BerlinLeadTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        self.snapshot=geography(self.c,*fixture(),"2026-12-14")["snapshot"]
        self.seed=json.loads((ROOT/"seed.json").read_text())
        self.links=json.loads((ROOT/"berlin_lead_links.json").read_text())
    def tearDown(self):self.c.close()
    def test_batch_and_replay(self):
        for _ in range(2):r=load(self.c,self.seed,self.links,self.snapshot)
        self.assertEqual((r["linked_leads"],r["districts"],r["organizations"]),(14,12,14))
        self.assertEqual(r["coverage"],{"in_review":12,"pending":60})
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity WHERE booking_status='confirmed'").fetchone()[0],0)
    def test_preserve_manual_financial_data(self):
        load(self.c,self.seed,self.links,self.snapshot)
        self.c.execute("UPDATE opportunity SET fee_eur='1000',booking_status='reviewed' WHERE id='berlin-klassik-spandau-research'");self.c.commit()
        load(self.c,self.seed,self.links,self.snapshot)
        self.assertEqual(self.c.execute("SELECT fee_eur,booking_status FROM opportunity WHERE id='berlin-klassik-spandau-research'").fetchone(),("1000","reviewed"))
    def test_incomplete(self):
        with self.assertRaises(ValueError):load(self.c,self.seed,[x for x in self.links if x["district_code"]!="11000012"],self.snapshot)
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization").fetchone()[0],0)
    def test_application(self):
        load(self.c,self.seed,self.links,self.snapshot)
        self.assertEqual(self.c.execute("SELECT evidence_level,fee_eur FROM opportunity WHERE id='berlin-klassik-spandau-research'").fetchone(),("official_application",None))
if __name__=="__main__":unittest.main()
