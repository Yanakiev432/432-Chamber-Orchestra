import json,sqlite3,unittest
from international_bootstrap import init
from berlin_alkis import load,parse,CATEGORIES
def fixture():
    geom={"type":"Polygon","coordinates":[[[13.2,52.4],[13.3,52.4],[13.3,52.5],[13.2,52.4]]]}
    def doc(rows):
        return json.dumps({"type":"FeatureCollection","numberMatched":len(rows),"numberReturned":len(rows),"crs":{"properties":{"name":"urn:ogc:def:crs:EPSG::4326"}},"features":[{"properties":r,"geometry":geom} for r in rows]}).encode()
    return doc([{"name":f"110000{i:02}","namgem":str(i)} for i in range(1,13)]),doc([{"sch":f"110000{1+i%12:02}{i:04}","nam":str(i)} for i in range(97)])
class BerlinTests(unittest.TestCase):
    def setUp(self):self.c=sqlite3.connect(":memory:");init(self.c)
    def tearDown(self):self.c.close()
    def test_import_and_replay(self):
        for _ in range(2):r=load(self.c,*fixture(),"2026-12-14")
        self.assertEqual((r["districts"],r["neighborhoods"],r["research_cells"]),(12,97,72))
        self.assertEqual(self.c.execute("SELECT count(*) FROM itbs_geo_boundary").fetchone()[0],109)
        self.assertEqual(self.c.execute("SELECT count(*) FROM etbs_geo_unit WHERE scheme='berlin_alkis' AND parent_id IS NOT NULL").fetchone()[0],97)
    def test_partial(self):
        a,b=fixture();d=json.loads(a);d["numberMatched"]=13
        with self.assertRaises(ValueError):load(self.c,json.dumps(d).encode(),b,"2026-12-14")
    def test_invalid_parent(self):
        a,b=fixture();d=json.loads(b);d["features"][0]["properties"]["sch"]="110000990000"
        with self.assertRaises(ValueError):load(self.c,a,json.dumps(d).encode(),"2026-12-14")
    def test_axis_swap(self):
        a,b=fixture();d=json.loads(a);d["features"][0]["geometry"]["coordinates"][0][0]=[52.4,13.2]
        with self.assertRaises(ValueError):load(self.c,json.dumps(d).encode(),b,"2026-12-14")
    def test_review_requires_evidence(self):
        load(self.c,*fixture(),"2026-12-14")
        with self.assertRaises(sqlite3.IntegrityError):self.c.execute("UPDATE itbs_research_cell SET state='reviewed'")
    def test_no_fake_leads(self):
        r=load(self.c,*fixture(),"2026-12-14");self.assertEqual(r["reviewed_cells"],0)
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization").fetchone()[0],0)
if __name__=="__main__":unittest.main()
