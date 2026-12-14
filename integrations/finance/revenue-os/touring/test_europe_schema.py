import sqlite3,unittest
from europe_bootstrap import init
class EuropeanSchemaTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        init(self.c)
        self.c.execute("INSERT INTO etbs_source(id,source_kind,locator,observed_at,license_status) VALUES('s','fixture','synthetic','2026-12-14','test')")
    def tearDown(self): self.c.close()
    def geo(self,id,country,scheme,level,parent=None):
        self.c.execute("INSERT INTO etbs_geo_unit(id,country_code,scheme,external_id,native_level,native_name,parent_id,source_id) VALUES(?,?,?,?,?,?,?,'s')",(id,country,scheme,id,level,id,parent))
    def test_scope_and_idempotence(self):
        n=init(self.c)
        self.assertEqual(n,50)
        self.assertEqual(init(self.c),n)
        self.assertEqual(self.c.execute("SELECT code_scheme FROM etbs_country WHERE code='XK'").fetchone()[0],"project-code")
    def test_different_hierarchies(self):
        self.geo("bavaria","DE","native","Bundesland")
        self.geo("district","DE","native","Landkreis","bavaria")
        self.geo("municipality","DE","native","Gemeinde","district")
        self.geo("oblast","BG","native","oblast")
        self.geo("obshtina","BG","native","obshtina","oblast")
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_geo_unit").fetchone()[0],5)
    def test_cross_country_parent_rejected(self):
        self.geo("de","DE","native","Land")
        with self.assertRaises(sqlite3.IntegrityError): self.geo("bg","BG","native","oblast","de")
    def test_cross_scheme_parent_rejected(self):
        self.geo("native","DE","native","Land")
        with self.assertRaises(sqlite3.IntegrityError):self.geo("stat","DE","NUTS","NUTS2","native")
    def test_cycle_rejected(self):
        self.geo("a","DE","native","Land")
        self.geo("b","DE","native","Kreis","a")
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("UPDATE etbs_geo_unit SET parent_id='b' WHERE id='a'")
    def test_venue_country_match(self):
        self.geo("a","DE","native","Land")
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("INSERT INTO etbs_venue(id,country_code,native_name,category,geo_unit_id,source_id,evidence_state) VALUES('v','BG','fixture','church','a','s','discovery')")
    def test_legacy_id_unique_per_source(self):
        self.c.execute("INSERT INTO etbs_legacy_ref VALUES('s','churches','1','venue','v1')")
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("INSERT INTO etbs_legacy_ref VALUES('s','churches','1','venue','v2')")
    def test_contract_requires_evidence(self):
        self.c.execute("INSERT INTO etbs_tour(id,name) VALUES('t','fixture')")
        with self.assertRaises(sqlite3.IntegrityError): self.c.execute("INSERT INTO etbs_stop(id,tour_id,sequence_no,state) VALUES('a','t',1,'contracted')")
    def test_currency_separation(self):
        self.c.execute("INSERT INTO etbs_tour(id,name) VALUES('t','fixture')")
        for id,cur in [('a','EUR'),('b','CHF')]:
            self.c.execute("INSERT INTO etbs_cash_item VALUES(?,'t',NULL,'income','ticket',?,100,'estimate',NULL)",(id,cur))
        self.assertEqual(self.c.execute("SELECT currency,total_minor FROM etbs_cash_by_currency ORDER BY currency").fetchall(),[('CHF',100),('EUR',100)])
    def test_settlement_requires_source(self):
        self.c.execute("INSERT INTO etbs_tour(id,name) VALUES('t','fixture')")
        with self.assertRaises(sqlite3.IntegrityError): self.c.execute("INSERT INTO etbs_cash_item VALUES('a','t',NULL,'income','fee','EUR',100,'settled',NULL)")
    def test_preserve_existing(self):
        self.c.execute("INSERT INTO organization VALUES('o','Fixture','agency','DE',NULL,'https://example.org')")
        init(self.c)
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization").fetchone()[0],1)
if __name__=="__main__":unittest.main()
