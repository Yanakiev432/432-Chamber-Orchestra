import unittest,sqlite3,json
from international_bootstrap import init as base_init
from festival_registry import init,ROOT
class FestivalTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:");base_init(self.c)
        self.rows=json.loads((ROOT/"festival_seed.json").read_text(encoding="utf-8"))
    def tearDown(self):self.c.close()
    def test_seed_and_replay(self):
        for _ in range(2):r=init(self.c,self.rows)
        self.assertEqual((r["festivals"],r["series"],r["editions"]),(22,1,21))
        self.assertEqual(r["known_deadlines"],0)
    def test_contract_evidence(self):
        init(self.c,self.rows)
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("INSERT INTO itbs_festival_offer(id,festival_id,edition_key,state) VALUES('a','mosel','2027','contracted')")
    def test_keep_manual_review(self):
        init(self.c,self.rows)
        self.c.execute("UPDATE itbs_festival SET status='qualified' WHERE id='mosel'")
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT status FROM itbs_festival WHERE id='mosel'").fetchone()[0],"qualified")
    def test_no_invented_finance(self):
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_festival_offer").fetchone()[0],0)
    def test_dates(self):
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT starts,ends FROM itbs_festival_edition WHERE festival_id='shmf'").fetchone(),("2027-07-03","2027-08-29"))
    def test_contemporary_profiles(self):
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_festival_genre WHERE genre='contemporary_experimental'").fetchone()[0],5)
        self.assertEqual(self.c.execute("SELECT artistic_director,booking_channel FROM itbs_festival WHERE id='darmstadt-neue-musik'").fetchone(),("Thomas Schäfer","imd@darmstadt.de"))
        self.assertEqual(self.c.execute("SELECT starts,ends FROM itbs_festival_edition WHERE festival_id='donaueschingen-neue-musik'").fetchone(),("2027-10-14","2027-10-17"))
    def test_individual_approaches(self):
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_festival_approach").fetchone()[0],23)
        self.assertEqual(self.c.execute("SELECT count(DISTINCT research_hypothesis) FROM itbs_festival_approach").fetchone()[0],23)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_festival WHERE locality='Berlin'").fetchone()[0],9)
        self.c.execute("UPDATE itbs_festival_approach SET state='reviewed',research_hypothesis='Owner reviewed' WHERE festival_id='mosel'")
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT research_hypothesis FROM itbs_festival_approach WHERE festival_id='mosel'").fetchone()[0],"Owner reviewed")
    def test_series_without_edition(self):
        init(self.c,self.rows)
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_festival_edition WHERE festival_id='haigst-series'").fetchone()[0],0)
if __name__=="__main__":unittest.main()
