import sqlite3,tempfile,unittest,os
from contextlib import closing
from pathlib import Path
from international_bootstrap import init
from bkg_geography import load
from test_bkg_geography import doc
from unittest.mock import patch
from regional_discovery import boundaries,import_region
from venue_discovery import representative
from test_venue_discovery import point
class RegionTests(unittest.TestCase):
    def test_geometry_not_berlin(self):
        p=point(8.8,53.1)
        with self.assertRaises(ValueError):representative(p,"POINT")
        self.assertEqual(representative(p,"POINT",(5,47,16,56)),((8.8,53.1),"source_point"))
    def test_boundary_selection(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"d.sqlite3"
            with closing(sqlite3.connect(db)) as c:
                init(c)
                raws=[doc([(f"{i:02}",str(i),"Land",4) for i in range(1,17)]),doc([("091","Oberbayern","Regierungsbezirk",4)]),doc([("04011","Bremen","Kreisfreie Stadt",4),("04012","Bremerhaven","Kreisfreie Stadt",4),("09162","München","Kreisfreie Stadt",4)])]
                with patch("bkg_geography.LEVELS",(("lan",2,16),("rbz",3,1),("krs",5,3))):r=load(c,raws,"2026-12-15")
            self.assertEqual([x[0] for x in boundaries(db,r["snapshot"],"04")],["04011","04012"])
            with self.assertRaises(ValueError):boundaries(db,"0"*64,"04")
    def test_existing_output_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"existing";p.touch()
            with self.assertRaises(ValueError):import_region(db=p,gpkg=p,archive=p,domain=p,snapshot="a"*64,land="04",archive_sha="b"*64)
if __name__=="__main__":unittest.main()
