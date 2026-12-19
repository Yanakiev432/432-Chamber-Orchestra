import copy
import json
import sqlite3
import unittest
from international_bootstrap import init
from registry import seed
from dach_opportunity_import import load,ROOT,FILE
class DACHTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        seed(self.c,json.loads((ROOT/"seed.json").read_text()))
        self.doc=json.loads((ROOT/FILE).read_text())
    def tearDown(self):self.c.close()
    def test_import_replay(self):
        self.assertEqual(load(self.c,self.doc)["inserted"],4)
        self.assertEqual(load(self.c,self.doc)["inserted"],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity").fetchone()[0],54)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity WHERE booking_status='confirmed'").fetchone()[0],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity WHERE country IN ('AT','CH') AND fee_eur IS NOT NULL").fetchone()[0],0)
    def test_screened_out_not_imported(self):
        load(self.c,self.doc)
        for r in self.doc["screened_out"]:
            self.assertIsNone(self.c.execute("SELECT id FROM organization WHERE name=?",(r["name"],)).fetchone())
    def test_conflict_rolls_back(self):
        r=self.doc["records"][-1]
        with self.c:self.c.execute("INSERT INTO organization VALUES(?,?,?,?,?,?)",(r["key"],"Existing","local_promoter",r["country"],r["locality"],r["url"]))
        with self.assertRaisesRegex(ValueError,"ORG_CONFLICT"):load(self.c,self.doc)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity").fetchone()[0],50)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_regional_seed_batch").fetchone()[0],0)
    def test_replay_changed_rejected(self):
        load(self.c,self.doc);self.doc["records"][0]["qualification"]="changed"
        with self.assertRaisesRegex(ValueError,"BATCH_CONFLICT"):load(self.c,self.doc)
    def test_bad_evidence(self):
        self.doc["records"][0]["access"]="unavailable"
        with self.assertRaises(ValueError):load(self.c,self.doc)
if __name__=="__main__":unittest.main()
