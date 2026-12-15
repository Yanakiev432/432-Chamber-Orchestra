import unittest,json
from gleif_relationships import *
from test_gleif_bg import AUTH,row,page
from gleif_bg import ingest_batch
CHILD="529900T8BM49AURSDO55"
PARENT="549300CJIDHZBCKJ7T95"
ASOF="2026-12-15T08:00:00Z"
def relationship(kind="direct",parent=PARENT,child=CHILD,asof=ASOF):
    return json.dumps({"data":{"id":"fixture-rel","type":"relationship-records","attributes":{"validFrom":"2026-01-01","validTo":None,"relationship":{"startNode":{"id":child,"type":"LEI"},"endNode":{"id":parent,"type":"LEI"},"type":KINDS[kind][0],"status":"ACTIVE"},"registration":{"status":"PUBLISHED","corroborationLevel":"FULLY_CORROBORATED"}}},"meta":{"goldenCopy":{"publishDate":asof}}}).encode()
def exception(kind="direct",child=CHILD):
    return json.dumps({"data":{"id":"fixture-exc","type":"reporting-exceptions","attributes":{"lei":child,"category":KINDS[kind][1],"reason":"NO_LEI","validFrom":None,"validTo":None}},"meta":{"goldenCopy":{"publishDate":ASOF}}}).encode()
def profile():
    r=row(lei=PARENT,registry="RA000065")
    return json.dumps({"data":r,"meta":{"goldenCopy":{"publishDate":ASOF}}}).encode()
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close)
    self.c.executescript(SCHEMA+INTERNATIONAL_SCHEMA+SCHEMA_X+SCHEMA_R)
    self.c.execute("INSERT INTO entity VALUES('BG','EIK','204925949')");self.c.commit()
    self.bid=ingest_batch(self.c,[page([row()])],AUTH,1)
 def test_record(self):
    r=parse(relationship(),CHILD,"direct","relationship",ASOF);self.assertEqual(r[:2],("reported_relationship",PARENT))
 def test_exception(self):
    r=parse(exception(),CHILD,"direct","exception",ASOF);self.assertEqual(r[0],"reporting_exception");self.assertIsNone(r[1])
 def test_wrong_direction(self):
    self.assertRaises(ValueError,parse,relationship(),CHILD,"ultimate","relationship",ASOF)
 def test_wrong_child(self):
    self.assertRaises(ValueError,parse,relationship(child=PARENT),CHILD,"direct","relationship",ASOF)
 def test_drift(self):
    self.assertRaises(ValueError,parse,relationship(asof="different"),CHILD,"direct","relationship",ASOF)
 def test_parent(self):
    self.assertEqual(parse_parent(profile(),PARENT,ASOF)[2],PARENT)
 def test_ingest_replay(self):
    req=[("204925949",CHILD,"direct","relationship",BASE+CHILD+"/direct-parent-relationship")]
    self.assertEqual(ingest(self.c,self.bid,ASOF,req,[relationship()],{PARENT:profile()}),1)
    self.assertEqual(ingest(self.c,self.bid,ASOF,req,[relationship()],{PARENT:profile()}),1)
    self.assertEqual(report(self.c,self.bid)["rows"],1);self.assertEqual(report(self.c,self.bid)["distinct_parents"],1)
 def test_missing_parent(self):
    req=[("204925949",CHILD,"direct","relationship",BASE+CHILD+"/direct-parent-relationship")]
    self.assertRaises(ValueError,ingest,self.c,self.bid,ASOF,req,[relationship()],{})
if __name__=="__main__":unittest.main()
