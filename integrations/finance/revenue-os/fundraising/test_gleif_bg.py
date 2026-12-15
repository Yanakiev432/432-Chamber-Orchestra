import json,unittest
from registry import connect,SCHEMA
from international import INTERNATIONAL_SCHEMA
from gleif_bg import *
AUTH=json.dumps({"data":{"id":"RA000065","attributes":{"code":"RA000065","internationalName":"Commercial Register","jurisdictions":[{"countryCode":"BG"}]}}}).encode()
def row(lei="529900T8BM49AURSDO55",eik="204925949",registry="RA000065",category="GENERAL"):
    return {"id":lei,"attributes":{"lei":lei,"entity":{"legalName":{"name":"Fixture"},"legalAddress":{"country":"BG"},"category":category,"jurisdiction":"BG","registeredAt":{"id":registry},"registeredAs":eik,"status":"ACTIVE"},"registration":{"status":"ISSUED"}}}
def page(rows,number=1,total=1,size=1,asof="2026-12-15T08:00:00Z"):
    return json.dumps({"data":rows,"meta":{"goldenCopy":{"publishDate":asof},"pagination":{"currentPage":number,"perPage":size,"from":(number-1)*size+1,"to":min(number*size,total),"total":total,"lastPage":(total+size-1)//size}}}).encode()
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA+INTERNATIONAL_SCHEMA+SCHEMA_X)
    self.c.execute("INSERT INTO entity VALUES('BG','EIK','204925949')");self.c.commit()
 def test_full_replay(self):
    a=page([row()]);b=ingest_batch(self.c,[a],AUTH,1);self.assertEqual(b,ingest_batch(self.c,[a],AUTH,1))
    self.assertEqual(summary(self.c,b)["candidate_links"],{"review_required":1})
 def test_wrong_registry(self):
    b=ingest_batch(self.c,[page([row(registry="RA000066")])],AUTH,1);self.assertEqual(summary(self.c,b)["matched_eik"],0)
 def test_sole_proprietor(self):
    b=ingest_batch(self.c,[page([row(category="SOLE_PROPRIETOR")])],AUTH,1);self.assertEqual(summary(self.c,b)["projected_count"],0)
 def test_incomplete(self):
    self.assertRaises(ValueError,ingest_batch,self.c,[page([row()],total=2)],AUTH,1)
    self.assertEqual(self.c.execute("SELECT count(*) FROM gleif_bg_batch").fetchone()[0],0)
 def test_drift(self):
    self.assertRaises(ValueError,validate_batch,[page([row()],total=2),page([row()],number=2,total=2,asof="different")],AUTH,1)
 def test_duplicate(self):
    self.assertRaises(ValueError,validate_batch,[page([row()],total=2),page([row()],number=2,total=2)],AUTH,1)
 def test_authority(self):
    self.assertRaises(ValueError,authority,AUTH.replace(b"Commercial Register",b"Wrong"))
 def test_invalid_key(self):
    b=ingest_batch(self.c,[page([row(eik="204925948")])],AUTH,1);self.assertEqual(summary(self.c,b)["matched_eik"],0)
 def test_bounds(self):
    self.assertRaises(ValueError,url,41);self.assertRaises(ValueError,url,1,201)
if __name__=="__main__":unittest.main()
