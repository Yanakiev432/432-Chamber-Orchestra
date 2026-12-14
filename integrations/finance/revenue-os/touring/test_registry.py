import json, tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
from registry import open_db, import_osm, seed, stats, candidate

def sample():
    return {"elements":[
        {"type":"node","id":1,"lat":48.14,"lon":11.58,"tags":{"amenity":"place_of_worship","religion":"christian","name":"Synthetic church","website":"https://example.org","addr:city":"München"}},
        {"type":"way","id":2,"center":{"lat":48.15,"lon":11.59},"tags":{"amenity":"theatre","theatre:type":"concert_hall","name":"Synthetic hall"}},
        {"type":"node","id":3,"lat":48.14,"lon":11.58,"tags":{"amenity":"place_of_worship","religion":"other"}},
        {"type":"node","id":4,"lat":48.14,"lon":11.58,"tags":{"amenity":"theatre","website":"javascript:alert(1)"}},
        {"type":"node","id":5,"lat":0,"lon":0,"tags":{"amenity":"theatre"}}]}
class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.c=open_db(Path(self.temp.name)/"db.sqlite3")
    def tearDown(self):
        self.c.close();self.temp.cleanup()
    def test_import(self):
        self.assertEqual(import_osm(self.c,json.dumps(sample()).encode(),"2026-12-14"),3)
        s=stats(self.c);self.assertEqual(s["osm_objects_not_unique_venues"],3)
        self.assertEqual(s["with_website"],1);self.assertEqual(s["named_objects"],2)
        self.assertEqual(s["municipality_ags_unresolved"],3)
        self.assertEqual(s["by_category"],{"christian_worship":1,"concert_hall":1,"theatre":1})
    def test_replay(self):
        raw=json.dumps(sample()).encode()
        for i in range(2):import_osm(self.c,raw,"2026-12-14")
        self.assertEqual(stats(self.c)["osm_objects_not_unique_venues"],3)
        self.assertEqual(self.c.execute("SELECT count(*) FROM import_run").fetchone()[0],1)
    def test_reject_partial(self):
        d=sample();d["remark"]="timeout"
        with self.assertRaises(ValueError):import_osm(self.c,json.dumps(d).encode(),"2026-12-14")
        self.assertEqual(stats(self.c)["osm_objects_not_unique_venues"],0)
    def test_seed(self):
        d=json.loads(Path(__file__).with_name("seed.json").read_text())
        for i in range(2):seed(self.c,d)
        self.assertEqual(stats(self.c)["organizations"],len(d["organizations"]))
        self.assertEqual(stats(self.c)["confirmed_bookings"],0)
        self.assertEqual(stats(self.c)["researched_opportunities"],len(d["opportunities"]))
    def test_status_preservation(self):
        d=json.loads(Path(__file__).with_name("seed.json").read_text());seed(self.c,d)
        with self.c:self.c.execute("UPDATE opportunity SET booking_status='reviewed' WHERE id=?",(d["opportunities"][0]["id"],))
        seed(self.c,d)
        self.assertEqual(self.c.execute("SELECT booking_status FROM opportunity WHERE id=?",(d["opportunities"][0]["id"],)).fetchone()[0],"reviewed")
    def test_artistic_classification(self):
        d=json.loads(Path(__file__).with_name("seed.json").read_text());seed(self.c,d)
        s=stats(self.c)
        self.assertEqual(sum(s["artistic_fit"].values()),len(d["opportunities"]))
        self.assertEqual(s["artistic_fit"]["classical_instrumental"],25)
        self.assertEqual(s["artistic_fit"]["peer_model_only"],4)
    def test_distinct_admission_model(self):
        d=json.loads(Path(__file__).with_name("seed.json").read_text());seed(self.c,d)
        self.assertEqual(self.c.execute("SELECT artistic_fit,admission_model FROM artistic_profile WHERE opportunity_id='hahnenklee-research'").fetchone(),("classical_instrumental","voluntary_collection"))
        self.assertEqual(self.c.execute("SELECT artistic_fit,admission_model FROM artistic_profile WHERE opportunity_id='lippoldsberg-research'").fetchone(),("classical_instrumental","ticket_receipts"))
    def test_baden_wuerttemberg_seed(self):
        d=json.loads(Path(__file__).with_name("seed.json").read_text());seed(self.c,d)
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization WHERE id LIKE 'bw-%'").fetchone()[0],18)
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization WHERE id LIKE 'bw-office-%' AND role='municipal_referral'").fetchone()[0],6)
        self.assertEqual(self.c.execute("SELECT count(*) FROM opportunity WHERE id LIKE 'bw-%' AND booking_status='confirmed'").fetchone()[0],0)
    def test_no_contact_guess(self):
        import_osm(self.c,json.dumps(sample()).encode(),"2026-12-14")
        self.assertIsNone(self.c.execute("SELECT municipality_ags FROM venue_candidate WHERE osm_id=1").fetchone()[0])
    def test_no_unsafe_url(self):
        self.assertIsNone(candidate(sample()["elements"][3])[10])
    def test_invalid_venue_coords(self):
        self.assertIsNone(candidate(sample()["elements"][4]))
if __name__=="__main__":unittest.main()
