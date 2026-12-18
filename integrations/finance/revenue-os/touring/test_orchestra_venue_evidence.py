import copy
import json
import sqlite3
import unittest
from pathlib import Path
from international_bootstrap import init
from registry import seed
from orchestra_venue_evidence import load, validate, FILE, ROOT

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        init(self.c)
        seed(self.c,json.loads((ROOT/"seed.json").read_text(encoding="utf-8")))
        self.doc=json.loads((ROOT/FILE).read_text(encoding="utf-8"))
    def tearDown(self):
        self.c.close()
    def test_import_and_replay(self):
        r=load(self.c,self.doc)
        self.assertEqual((r["contemporary_peer_profiles"],r["official_identity_profiles"],r["known_published_capacity"],r["confirmed_bookings"]),(8,6,2,0))
        self.assertEqual(load(self.c,self.doc),r)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_venue_org").fetchone()[0],4)
        self.assertEqual(self.c.execute("PRAGMA foreign_key_check").fetchall(),[])
    def test_unknowns_stay_unknown(self):
        load(self.c,self.doc)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_venue WHERE capacity IS NULL").fetchone()[0],4)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_venue WHERE stage_width_m IS NOT NULL OR stage_depth_m IS NOT NULL").fetchone()[0],0)
    def test_no_promotion(self):
        self.doc["venues"][0]["booking_state"]="confirmed"
        with self.assertRaisesRegex(ValueError,"UNAUTHORIZED_PROMOTION"): validate(self.doc)
    def test_conflicting_observation(self):
        load(self.c,self.doc)
        before=self.c.serialize()
        altered=copy.deepcopy(self.doc); altered["peers"][0]["observation"]="changed"
        with self.assertRaisesRegex(ValueError,"OBSERVATION_CONFLICT"): load(self.c,altered)
        self.assertEqual(self.c.serialize(),before)
    def test_atomic_foreign_key_failure(self):
        self.doc["venues"][-1]["organization_id"]="missing";self.doc["venues"][-1]["relationship"]="documented_programmer"
        with self.assertRaises(sqlite3.IntegrityError): load(self.c,self.doc)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_contemporary_peer_evidence").fetchone()[0],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_venue").fetchone()[0],0)
    def test_bad_capacity(self):
        self.doc["venues"][0]["capacity"]=True
        with self.assertRaisesRegex(ValueError,"CAPACITY"):validate(self.doc)
    def test_bad_url(self):
        self.doc["venues"][0]["source"]="https://a:b@example.org/"
        with self.assertRaisesRegex(ValueError,"INVALID_SOURCE_URL"):validate(self.doc)

if __name__=="__main__": unittest.main()
