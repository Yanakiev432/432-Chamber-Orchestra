import sqlite3,unittest
from international_bootstrap import init
from geonames_import import load,parse
class GeoTests(unittest.TestCase):
    def setUp(self):self.c=sqlite3.connect(":memory:");init(self.c)
    def tearDown(self):self.c.close()
    def test_import_idempotent(self):
        a=b"DE.1\tFixture\tFixture\t1\nJP.2\tFixture2\tFixture2\t2\n"
        b=b"DE.1.2\tDistrict\tDistrict\t3\nJP.9.4\tOther\tOther\t4\n"
        for _ in range(2):
            r=load(self.c,a,b,"2026-12-14");self.assertEqual(r["adm2_without_source_parent"],1)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_geo_unit").fetchone()[0],4)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_geo_unit WHERE parent_id IS NOT NULL").fetchone()[0],1)
    def test_malformed(self):
        with self.assertRaises(ValueError):parse(b"DE.1\tbad",1,{"DE"})
    def test_exclude_outside_scope(self):
        self.assertEqual(parse(b"US.1\tName\tName\t1\n",1,{"DE"}),{})
if __name__=="__main__":unittest.main()
