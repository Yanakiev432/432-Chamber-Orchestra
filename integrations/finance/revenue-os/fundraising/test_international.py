import unittest,json
from registry import *
from international import *
def example(country='DE'):
    lei='529900T8BM49AURSDO55'
    return json.dumps({'data':[{'id':lei,'attributes':{'lei':lei,'entity':{'legalName':{'name':'Example'},'legalAddress':{'country':country},'category':'GENERAL','jurisdiction':country,'registeredAt':{'id':'RA000001'},'registeredAs':'123','status':'ACTIVE'},'registration':{'status':'ISSUED'}}}],'meta':{'goldenCopy':{'publishDate':'2026-12-15T08:00:00Z'}}}).encode()
class InternationalTests(unittest.TestCase):
 def setUp(self):
    self.c=connect(':memory:');self.addCleanup(self.c.close);self.c.executescript(SCHEMA+INTERNATIONAL_SCHEMA)
 def test_lei(self):
    self.assertTrue(valid_lei('529900T8BM49AURSDO55'));self.assertFalse(valid_lei('529900T8BM49AURSDO54'))
 def test_url_bound(self):
    self.assertRaises(ValueError,gleif_url,'https://evil',10);self.assertRaises(ValueError,gleif_url,'DE',26)
 def test_replay(self):
    d=example();parsed=parse_gleif(d,'DE',10);self.assertEqual(ingest(self.c,'gleif_DE',d,parsed),ingest(self.c,'gleif_DE',d,parsed))
    self.assertEqual(self.c.execute('SELECT count(*) FROM international_detail').fetchone()[0],1)
 def test_wrong_country(self):
    self.assertRaises(ValueError,parse_gleif,example(),'FR',10)
 def test_nonprofit(self):
    d=json.dumps({'organizations':[{'ein':123456789,'name':'Example','state':'NY','subseccd':3}]}).encode()
    ingest(self.c,'propublica_arts',d,parse_propublica(d));self.assertEqual(summary(self.c)['entities'],1);self.assertEqual(summary(self.c)['qualified_opportunities'],0)
 def test_source_error(self):
    self.assertRaises(KeyError,parse_gleif,b'{}','DE',10)
if __name__=='__main__':unittest.main()
