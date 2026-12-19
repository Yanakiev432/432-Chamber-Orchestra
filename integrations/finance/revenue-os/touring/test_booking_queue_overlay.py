import datetime as dt
import json
import sqlite3
import unittest
from international_bootstrap import init
from registry import seed
from opportunity_review import load as load_reviews, FILE as REVIEW_FILE
from dach_opportunity_import import load as load_dach, FILE as DACH_FILE
from booking_research_queue import report, ROOT
class QueueOverlayTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        init(self.c);seed(self.c,json.loads((ROOT/"seed.json").read_text()))
        load_reviews(self.c,json.loads((ROOT/REVIEW_FILE).read_text()))
        load_dach(self.c,json.loads((ROOT/DACH_FILE).read_text()))
    def tearDown(self):self.c.close()
    def test_overlay(self):
        r=report(self.c,dt.date(2026,12,19));by={x["id"]:x for x in r["records"]}
        self.assertEqual(r["research_records"],54)
        self.assertEqual(sum(x["latest_review"] is not None for x in r["records"]),23)
        self.assertEqual(by["bw-continuo-research"]["queue"],"artistic_mismatch_review")
        self.assertEqual(by["memo-research"]["queue"],"source_recheck")
        self.assertEqual(by["ch-klassik-im-rueden-research"]["queue"],"small_ensemble_review")
        self.assertEqual(r["queue_counts"]["presenter_application"],3)
        self.assertTrue(all(not x["bookable"] for x in r["records"]))
    def test_asof(self):
        r=report(self.c,dt.date(2026,12,18));self.assertEqual(r["research_records"],50)
        self.assertTrue(all(x["latest_review"] is None for x in r["records"]))
    def test_later_review_supersedes(self):
        d=json.loads((ROOT/REVIEW_FILE).read_text());d["batch_id"]="test-later"
        row=d["observations"][0];row["opportunity_id"]="ch-schlosskonzerte-spiez-research"
        row.update(observed_date="2027-01-01",route="source_recheck",access="unavailable",url="https://www.schlosskonzerte-spiez.ch/bewerbung",observation="Recheck required",next_action="Verify current form")
        d["observations"]=[row];load_reviews(self.c,d)
        r=report(self.c,dt.date(2027,1,1));by={x["id"]:x for x in r["records"]}
        self.assertEqual(by[row["opportunity_id"]]["queue"],"source_recheck")
        self.assertEqual(by[row["opportunity_id"]]["latest_review"]["origin"],"dated_review")
    def test_read_only(self):
        before=self.c.serialize();report(self.c,dt.date(2026,12,19));self.assertEqual(before,self.c.serialize())
if __name__=="__main__":unittest.main()
