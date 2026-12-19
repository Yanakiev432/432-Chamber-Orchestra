import json,sqlite3,unittest
from pathlib import Path
from international_bootstrap import init
from historical_concerts import load,validate,FILES,ROOT
class HistoricalTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        self.raw=[(ROOT/f).read_text(encoding="utf-8") for f in FILES]
    def tearDown(self):self.c.close()
    def test_import_replay(self):
        for _ in range(2):r=load(self.c,self.raw)
        self.assertEqual((r["observations"],r["provisional_venue_keys"],r["cautions"]),(46,39,1))
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization").fetchone()[0],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_venue").fetchone()[0],0)
    def test_range_and_attendance(self):
        load(self.c,self.raw)
        self.assertEqual(self.c.execute("SELECT presale_minor,door_minor,range_min_minor,range_max_minor FROM itbs_historical_concert WHERE venue_key='cottbus' AND event_date='2011-11-13'").fetchone(),(None,None,1500,2100))
        self.assertEqual(self.c.execute("SELECT attendance_reported FROM itbs_historical_concert WHERE venue_key='forst'").fetchone()[0],325)
    def test_invalid_date(self):
        d=json.loads(self.raw[0]);d["records"][0]["date"]="2012-13"
        with self.assertRaises(ValueError):validate(json.dumps(d))
    def test_invalid_numeric(self):
        d=json.loads(self.raw[0]);d["records"][0]["presale_minor"]=True
        with self.assertRaises(ValueError):validate(json.dumps(d))
    def test_batch_fail_before_data(self):
        d=json.loads(self.raw[1]);d["records"][0]["event_evidence"]="contracted"
        with self.assertRaises(ValueError):load(self.c,[self.raw[0],json.dumps(d)])
        self.assertEqual(self.c.execute("SELECT count(*) FROM sqlite_master WHERE name='itbs_historical_batch'").fetchone()[0],0)
if __name__=="__main__":unittest.main()
