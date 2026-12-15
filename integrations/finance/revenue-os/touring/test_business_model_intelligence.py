import datetime as dt,json,sqlite3,unittest
from business_model_intelligence import date_bounds,recency,real_minor,report
from historical_concerts import load as old,FILES as OLD
from peer_reference import load,FILES,ROOT
from international_bootstrap import init
class BusinessIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");init(self.c)
        old(self.c,[(ROOT/f).read_text(encoding="utf-8") for f in OLD])
        load(self.c,[(ROOT/f).read_text(encoding="utf-8") for f in FILES])
    def tearDown(self):self.c.close()
    def test_bounds_and_decay(self):
        a,b=date_bounds("2024-02","month");self.assertEqual(b.day,29)
        asof=dt.date(2026,12,15);r=recency((a,b),asof,5)
        self.assertLess(r[0],r[1]);self.assertIsNone(recency(date_bounds("2027","year"),asof,5))
        self.assertLess(recency((a,b),asof,2)[0],r[0])
    def test_cpi(self):
        self.assertEqual(real_minor(1990,2012,"DE"),2645)
        self.assertIsNone(real_minor(1990,2012,"AT"));self.assertIsNone(real_minor(1990,2026,"DE"))
        self.assertIsNone(real_minor(1990,2012,"DE","CHF"))
    def test_actual_archive_and_gates(self):
        r=report(self.c,dt.date(2026,12,15));self.assertEqual(r["coverage"]["observations_available_as_of"],84)
        self.assertFalse(r["coverage"]["forecast_ready"])
        self.assertEqual(r["artists"]["bolschoi"]["future_announcements"],2)
        self.assertEqual(r["artists"]["madrigal"]["observations"],11)
        self.assertEqual(r["artists"]["madrigal"]["past_concert_label_observations"],8)
        self.assertTrue(all(x["year"]<=2026 for x in r["price_rows"]))
        self.assertTrue(all(x["real_2025_minor"] is None for x in r["price_rows"] if x["country"]!="DE"))
        self.assertTrue(all(x["category"] in ("presale","door") for x in r["price_summary"]))
    def test_no_lookahead(self):
        r=report(self.c,dt.date(2026,12,14));self.assertEqual(r["coverage"]["observations_available_as_of"],0)
    def test_no_write(self):
        before=self.c.serialize();report(self.c,dt.date(2026,12,15));self.assertEqual(before,self.c.serialize())
if __name__=="__main__":unittest.main()
