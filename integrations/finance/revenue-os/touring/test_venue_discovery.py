import sqlite3,struct,unittest
from venue_discovery import geometry,representative,poly_position,interior,assign,bbox,duplicate_pairs,load,summary,normalized
def point(x,y):
    return b"GP\x00\x01"+struct.pack("<iBI2d",100000,1,1,x,y)
def area(rings):
    poly=struct.pack("<BII",1,3,len(rings))+b"".join(struct.pack("<I",len(r))+b"".join(struct.pack("<2d",*p) for p in r) for r in rings)
    return b"GP\x00\x01"+struct.pack("<iBII",100000,1,6,1)+poly
def ring(x0,y0,x1,y1):
    return [(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]
def row(fid,name="Church",longitude=13.4):
    return ("gis_osm_pofw_free",fid,str(fid),"christian",name,normalized(name),"christian_worship",longitude,52.5,"source_point","11000001","Mitte","within_one_district")
def metadata():
    return dict(url="https://example.org/archive.zip",archive_sha="a"*64,gpkg_sha="b"*64,as_of="2026-12-08",snapshot="c"*64,now="2026-12-15")
class VenueDiscoveryTests(unittest.TestCase):
    def test_point(self):
        self.assertEqual(representative(point(13.4,52.5),"POINT"),((13.4,52.5),"source_point"))
    def test_bad_geometry(self):
        for v in (point(52.5,13.4),point(float("nan"),52.5),point(13.4,52.5)[:-1],point(13.4,52.5)+b"x"):
            with self.assertRaises((ValueError,struct.error)):geometry(v)
    def test_polygon_hole(self):
        poly=[ring(13.3,52.4,13.5,52.6),ring(13.35,52.45,13.45,52.55)]
        p,method=representative(area(poly),"MULTIPOLYGON")
        self.assertEqual(method,"interior_scanline")
        self.assertEqual(poly_position(p,poly),1)
        self.assertEqual(poly_position((13.4,52.5),poly),0)
    def test_district_assignment(self):
        a=[ring(13.3,52.4,13.4,52.6)];b=[ring(13.4,52.4,13.5,52.6)]
        bounds=[("A","a",[(bbox(a),a)]),("B","b",[(bbox(b),b)])]
        self.assertEqual(assign((13.35,52.5),bounds),("A","a","within_one_district"))
        self.assertEqual(assign((13.4,52.5),bounds),(None,None,"ambiguous"))
        self.assertEqual(assign((13.6,52.5),bounds),(None,None,"outside_or_boundary"))
    def test_duplicates_not_merged(self):
        rows=[row(1,"Church"),row(2," church ",13.4001),row(3,"Church",13.41)]
        self.assertEqual(len(list(duplicate_pairs(rows))),1)
        c=sqlite3.connect(":memory:")
        try:
            load(c,rows,**metadata());s=summary(c)
            self.assertEqual(s["raw_candidates"],3)
            self.assertEqual(s["possible_duplicate_pairs"],1)
            self.assertEqual(s["within_by_category"],{"christian_worship":3})
            with self.assertRaises(ValueError):load(c,rows,**metadata())
            self.assertEqual(summary(c)["raw_candidates"],3)
        finally:c.close()
    def test_invalid_hash(self):
        c=sqlite3.connect(":memory:")
        try:
            m=metadata();m["archive_sha"]="bad"
            with self.assertRaises(ValueError):load(c,[row(1)],**m)
        finally:c.close()
if __name__=="__main__":unittest.main()
