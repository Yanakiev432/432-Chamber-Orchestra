import datetime as dt
import json
import sqlite3
import unittest
from international_bootstrap import init
from registry import seed
from orchestra_venue_evidence import load,FILE
from booking_research_queue import report,ROOT
class QueueTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        seed(self.c,json.loads((ROOT/"seed.json").read_text(encoding="utf-8")))
        load(self.c,json.loads((ROOT/FILE).read_text(encoding="utf-8")))
    def tearDown(self):self.c.close()
    def test_queue_and_nonpromotion(self):
        r=report(self.c,dt.date(2026,12,18))
        self.assertEqual(r["research_records"],50)
        self.assertEqual(sum(r["queue_counts"].values()),50)
        self.assertEqual(len(r["venue_records"]),6)
        self.assertTrue(all(not v["bookable"] for v in r["records"]+r["venue_records"]))
        self.assertEqual(r["queue_counts"]["referral_only"],6)
    def test_artist_risk_and_application_distinguished(self):
        r=report(self.c,dt.date(2026,12,18));by={x["id"]:x for x in r["records"]}
        self.assertEqual(by["lippoldsberg-research"]["queue"],"artist_risk_review")
        self.assertEqual(by["berlin-klassik-spandau-research"]["queue"],"presenter_application")
    def test_no_lookahead_and_no_write(self):
        before=self.c.serialize();r=report(self.c,dt.date(2026,12,13))
        self.assertEqual(r["research_records"],0);self.assertEqual(r["venue_records"],[])
        self.assertEqual(before,self.c.serialize())
if __name__=="__main__":unittest.main()
