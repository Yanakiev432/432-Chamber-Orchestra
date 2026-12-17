import unittest
from music_foundations import *
CARD=b'<a class="c-archive-item funding-project" href="https://evs-musikstiftung.ch/en/funding-project/test/"><p class="c-archive-item_date">Event</p><h4 class="c-archive-item_title">New <em>Music</em></h4><p class="c-archive-item_project">Test ensemble</p></a>'
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA+SCHEMA_M)
 def test_unknown_amount(self):
    r=parse(CARD,"evs");self.assertIsNone(r[0][5]);self.assertEqual(r[0][3],"New Music")
 def test_replay(self):
    self.assertEqual(ingest(self.c,"evs",CARD),ingest(self.c,"evs",CARD));self.assertEqual(self.c.execute("SELECT count(*) FROM music_support_observation").fetchone()[0],1)
 def test_version(self):
    ingest(self.c,"evs",CARD);self.assertRaises(ValueError,ingest,self.c,"evs",CARD+b" ")
 def test_duplicate(self):
    self.assertRaises(ValueError,parse,CARD+CARD,"evs")
 def test_amp_header(self):
    self.assertRaises(ValueError,parse,b"<table><tr><th>wrong</th></tr></table>","amphion")
 def test_routes(self):
    seed_routes(self.c);r=report(self.c,"2026-12-18");self.assertEqual(len(r["routes"]),4);self.assertEqual(r["qualified_opportunities"],0);self.assertTrue(all(not x["qualified"] for x in r["routes"]))
 def test_expired(self):
    seed_routes(self.c);r=report(self.c,"2027-03-02");self.assertTrue(all(x["decision"]=="unknown" for x in r["routes"]));self.assertEqual(next(x for x in r["routes"] if x["route_id"]=="evs_2027")["call_state"],"closed")
if __name__=="__main__":unittest.main()
