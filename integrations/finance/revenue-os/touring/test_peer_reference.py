import json,sqlite3,unittest
from international_bootstrap import init
from historical_concerts import load as legacy,FILES as OLD
from peer_reference import load,validate,FILES,ROOT
class PeerReferenceTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        legacy(self.c,[(ROOT/f).read_text(encoding="utf-8") for f in OLD])
        self.raw=[(ROOT/f).read_text(encoding="utf-8") for f in FILES]
    def tearDown(self):self.c.close()
    def test_import_and_replay(self):
        for _ in range(2):r=load(self.c,self.raw)
        self.assertEqual((r["observations"],r["supplement"]),(84,38))
        self.assertEqual(r["by_artist"],{"gregorian":57,"madrigal":11,"bolschoi":14,"zarewitsch":2})
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_venue").fetchone()[0],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_historical_concert").fetchone()[0],46)
    def test_classification(self):
        load(self.c,self.raw)
        for key,expected in [("peer03-005",("liturgy","event_label","named_ensemble")),("peer03-007",("concert","event_label","unresolved_alias")),("peer03-008",("archive_lead","unknown","named_ensemble")),("peer03-011",("unresolved","publication_only","named_ensemble"))]:
            self.assertEqual(self.c.execute("SELECT event_kind,date_basis,identity_state FROM itbs_peer_observation WHERE record_key=?",(key,)).fetchone(),expected)
    def test_price_tiers_not_door(self):
        load(self.c,self.raw)
        self.assertEqual(self.c.execute("SELECT category,minor FROM itbs_peer_price p JOIN itbs_peer_observation o ON o.id=p.observation_id WHERE record_key='peer04-014' ORDER BY ordinal").fetchall(),[("unlabelled_tier",4600),("unlabelled_tier",5200),("unlabelled_tier",5800)])
    def test_future_not_performed(self):
        d=json.loads(self.raw[1]);d["historical"][12]["evidence"]="reported_performed"
        with self.assertRaises(ValueError):validate(json.dumps(d))
    def test_malformed_price(self):
        d=json.loads(self.raw[1]);d["historical"][1]["prices"]["door_minor"]=True
        with self.assertRaises(ValueError):validate(json.dumps(d))
    def test_correction_not_silent(self):
        load(self.c,self.raw);d=json.loads(self.raw[1]);d["historical"][0]["venue"]="wrong"
        with self.assertRaises(ValueError):load(self.c,[json.dumps(d)])
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_peer_observation").fetchone()[0],38)
if __name__=="__main__":unittest.main()
