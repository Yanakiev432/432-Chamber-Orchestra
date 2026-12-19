import copy
import datetime as dt
import json
import sqlite3
import unittest
from international_bootstrap import init
from registry import seed
from opportunity_review import ROOT,FILE,load,latest,report,validate
class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        seed(self.c,json.loads((ROOT/"seed.json").read_text()))
        self.doc=json.loads((ROOT/FILE).read_text())
    def tearDown(self):self.c.close()
    def test_batch_and_replay(self):
        before=self.c.execute("SELECT count(*) FROM opportunity").fetchone()[0]
        self.assertEqual(load(self.c,self.doc),{"batches":1,"revisions":19,"reviewed_opportunities":19})
        self.assertEqual(load(self.c,self.doc)["revisions"],19)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity").fetchone()[0],before)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity WHERE booking_status='confirmed'").fetchone()[0],0)
    def test_later_revision_and_asof(self):
        load(self.c,self.doc)
        d=copy.deepcopy(self.doc);d["batch_id"]="future";d["observations"]=d["observations"][:1]
        d["observations"][0]["observed_date"]="2027-01-01";d["observations"][0]["route"]="source_recheck"
        load(self.c,d)
        self.assertEqual(len(latest(self.c,dt.date(2026,12,18))),0)
        a=report(self.c,dt.date(2026,12,19));b=report(self.c,dt.date(2027,1,1))
        self.assertEqual(a["routes"]["open_application"],1)
        self.assertEqual(b["routes"]["open_application"],0)
        self.assertEqual(len(b["records"]),19)
    def test_immutable_and_same_day_conflict(self):
        load(self.c,self.doc)
        d=copy.deepcopy(self.doc);d["batch_id"]="conflict";d["observations"][0]["observation"]="changed"
        with self.assertRaisesRegex(ValueError,"DAY_CONFLICT"):load(self.c,d)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_opportunity_review_batch").fetchone()[0],1)
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("UPDATE itbs_opportunity_review SET route='bad'")
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("DELETE FROM itbs_opportunity_review")
    def test_reject_batch_mutation(self):
        load(self.c,self.doc);self.doc["observations"][0]["observation"]="changed"
        with self.assertRaisesRegex(ValueError,"BATCH_CONFLICT"):load(self.c,self.doc)
    def test_atomic_missing_opportunity(self):
        self.doc["observations"][-1]["opportunity_id"]="missing"
        with self.assertRaises(sqlite3.IntegrityError):load(self.c,self.doc)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_opportunity_review").fetchone()[0],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_opportunity_review_batch").fetchone()[0],0)
    def test_access_and_no_promotion(self):
        self.doc["observations"][0]["access"]="unavailable"
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_SOURCE"):validate(self.doc)
        self.doc["observations"][0]["route"]="source_recheck";self.doc["observations"][0]["accepted"]=True
        with self.assertRaisesRegex(ValueError,"NO_PROMOTION"):validate(self.doc)
if __name__=="__main__":unittest.main()
