import sqlite3,unittest,json
from international_bootstrap import init,travel_gate,GATES,ROOT
class InternationalTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
    def tearDown(self):self.c.close()
    def test_scope(self):
        rows=json.loads((ROOT/"international_markets.json").read_text())
        self.assertEqual(init(self.c),len(rows))
        for code in ("JP","KR","CN","MN","EG","RU","KZ","KG","TJ","TM","UZ","ZA","MA"):
            self.assertIsNotNone(self.c.execute("SELECT 1 FROM itbs_market_profile WHERE country_code=?",(code,)).fetchone())
    def test_russia_hold(self):
        self.assertEqual(travel_gate(self.c,"x","RU","2026-12-14")["reason"],"RESEARCH_HOLD")
    def test_no_evidence(self):
        self.assertEqual(set(travel_gate(self.c,"x","JP","2026-12-14")["missing"]),set(GATES))
    def test_unknown(self):
        self.assertFalse(travel_gate(self.c,"x","ZZ","2026-12-14")["ready"])
    def test_evidence_not_automatic_approval(self):
        self.c.execute("INSERT INTO etbs_tour(id,name) VALUES('t','test')")
        self.c.execute("INSERT INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES('fixture','test','test','2026-12-14','test')")
        for g in GATES:
            self.c.execute("INSERT INTO itbs_gate_evidence VALUES('t','JP',?,'verified','fixture','2026-12-14','2026-12-15')",(g,))
        r=travel_gate(self.c,"t","JP","2026-12-14")
        self.assertTrue(r["evidence_complete"]);self.assertFalse(r["ready"])
        self.assertEqual(len(travel_gate(self.c,"t","JP","2026-12-16")["missing"]),len(GATES))
    def test_snapshot(self):
        self.assertEqual(self.c.execute("SELECT level FROM itbs_advisory_snapshot WHERE country_code='RU'").fetchone()[0],4)
if __name__=="__main__":unittest.main()
