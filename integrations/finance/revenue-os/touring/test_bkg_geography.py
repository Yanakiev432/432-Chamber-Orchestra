import json,unittest,sqlite3
from bkg_geography import parse,load
from international_bootstrap import init
from unittest.mock import patch
def doc(rows):
    g={"type":"Polygon","coordinates":[[[9,50],[10,50],[10,51],[9,50]]]}
    f=[{"properties":{"ags":code,"sn_l":code[:2],"gen":name,"bez":level,"gf":gf},"geometry":g} for code,name,level,gf in rows]
    return json.dumps({"type":"FeatureCollection","numberMatched":len(f),"numberReturned":len(f),"crs":{"properties":{"name":"urn:ogc:def:crs:CRS::84"}},"features":f}).encode()
class BKGTests(unittest.TestCase):
    def test_water_not_extra_unit(self):
        r=parse(doc([("04011","Bremen","Kreisfreie Stadt",4),("04011","Bremen","Kreisfreie Stadt",2)]),"krs",5,1)
        self.assertEqual(list(r),["04011"])
    def test_duplicate_land_rejected(self):
        with self.assertRaises(ValueError):parse(doc([("04011","Bremen","Kreisfreie Stadt",4)]*2),"krs",5,1)
    def test_partial_response(self):
        d=json.loads(doc([("04011","Bremen","Kreisfreie Stadt",4)]));d["numberMatched"]=2
        with self.assertRaises(ValueError):parse(json.dumps(d).encode(),"krs",5,1)
    def test_hierarchy_and_replay(self):
        c=sqlite3.connect(":memory:")
        try:
            init(c)
            raws=[doc([(f"{i:02}",str(i),"Land",4) for i in range(1,17)]),doc([("091","Oberbayern","Regierungsbezirk",4)]),doc([("09162","München","Kreisfreie Stadt",4),("04011","Bremen","Kreisfreie Stadt",4),("11000","Berlin","Kreisfreie Stadt",4)])]
            with patch("bkg_geography.LEVELS",(("lan",2,16),("rbz",3,1),("krs",5,3))):
                for _ in range(2):r=load(c,raws,"2026-12-15")
            self.assertEqual(c.execute("SELECT count(*) FROM etbs_geo_unit WHERE scheme='bkg_vg250_land'").fetchone()[0],20)
            self.assertEqual(c.execute("SELECT p.external_id FROM etbs_geo_unit g JOIN etbs_geo_unit p ON p.id=g.parent_id WHERE g.external_id='09162'").fetchone()[0],"091")
            self.assertEqual(c.execute("SELECT p.external_id FROM etbs_geo_unit g JOIN etbs_geo_unit p ON p.id=g.parent_id WHERE g.external_id='04011'").fetchone()[0],"04")
            self.assertEqual(c.execute("SELECT count(*) FROM itbs_research_cell").fetchone()[0],12)
        finally:c.close()
if __name__=="__main__":unittest.main()
