import unittest,json
from funding_graph import *
PEER="GB-CHC-226894"
def fixture(value=10,paid=None,peer=PEER,license="https://creativecommons.org/licenses/by/4.0/"):
    a={"id":"360G-example-1","title":"Music","currency":"GBP","awardDate":"2025-01-01","amountAwarded":value,"fundingOrganization":[{"id":"GB-CHC-1081766","name":"Example"}],"recipientOrganization":[{"id":peer,"name":"Peer"}]}
    if paid is not None:a["amountDisbursed"]=paid
    return json.dumps({"count":1,"next":None,"previous":None,"results":[{"grant_id":a["id"],"data":a,"data_license":{"url":license},"publisher":{"org_id":"GB-CHC-1081766"},"funders":[{"org_id":"GB-CHC-1081766"}],"recipients":[{"org_id":peer}]}]}).encode()
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA+SCHEMA_G)
 def test_replay(self):
    b=fixture();self.assertEqual(ingest(self.c,PEER,b),ingest(self.c,PEER,b));self.assertEqual(report(self.c,"2026-12-16")["unique_nonconflicting_awards"],1)
 def test_amount_exact(self):
    ingest(self.c,PEER,fixture(10.21));r=report(self.c,"2026-12-16");self.assertEqual(r["awarded_by_currency"],{"GBP":"10.21"});self.assertEqual(r["disbursed_known_count"],0)
 def test_paid_zero(self):
    ingest(self.c,PEER,fixture(paid=0));self.assertEqual(report(self.c,"2026-12-16")["disbursed_known_count"],1)
 def test_conflict(self):
    ingest(self.c,PEER,fixture(10));ingest(self.c,PEER,fixture(11));r=report(self.c,"2026-12-16");self.assertEqual(r["conflicting_awards"],1);self.assertEqual(r["unique_nonconflicting_awards"],0)
 def test_same_content_other_snapshot(self):
    ingest(self.c,PEER,fixture());ingest(self.c,PEER,fixture()+b" ");self.assertEqual(report(self.c,"2026-12-16")["unique_nonconflicting_awards"],1)
 def test_screening_expires(self):
    seed_screening(self.c);self.assertEqual(decision(self.c,"GB-CHC-1081766","2026-12-16"),"closed");self.assertEqual(decision(self.c,"GB-CHC-1081766","2027-02-01"),"unknown")
 def test_incomplete(self):
    b=fixture().replace(b'"count": 1',b'"count": 2');self.assertRaises(ValueError,ingest,self.c,PEER,b)
 def test_invalid_license(self):
    self.assertRaises(ValueError,parse,fixture(license="https://example.org"),PEER)
 def test_recipient(self):
    self.assertRaises(ValueError,parse,fixture(peer="GB-CHC-289294"),PEER)
 def test_verified_alias(self):
    alias='GB-COH-12345678';d=json.loads(fixture());d['results'][0]['recipients'][0]['org_id']=alias;d['results'][0]['data']['recipientOrganization'][0]['id']=alias
    raw=json.dumps(d).encode();org=json.dumps({'org_id':PEER,'self':BASE+PEER+'/','linked_orgs':[{'org_id':alias}]}).encode()
    self.assertRaises(ValueError,ingest,self.c,PEER,raw)
    ingest(self.c,PEER,raw,org);row=self.c.execute('SELECT recipient_id,raw_recipient_id FROM grant_unique').fetchone();self.assertEqual(tuple(row),(PEER,alias))
    self.assertEqual(self.c.execute('SELECT count(*) FROM funding_peer_alias').fetchone()[0],1)
 def test_wrong_org(self):
    self.assertRaises(ValueError,parse_org,b'{"org_id":"other"}',PEER)
 def test_space_id_collision(self):
    ingest(self.c,PEER,fixture());d=json.loads(fixture());d['results'][0]['grant_id']+=' ';d['results'][0]['data']['id']+=' '
    ingest(self.c,PEER,json.dumps(d).encode());self.assertEqual(report(self.c,'2026-12-16')['unique_nonconflicting_awards'],0)
 def test_page_duplicate(self):
    d=json.loads(fixture());d['count']=2;d['results']*=2;raw=json.dumps(d).encode();ingest(self.c,PEER,raw)
    self.assertEqual(report(self.c,'2026-12-16')['unique_nonconflicting_awards'],1)
 def test_page_conflict(self):
    d=json.loads(fixture());d['count']=2;d['results']+=json.loads(fixture(11))['results']
    self.assertRaises(ValueError,ingest,self.c,PEER,json.dumps(d).encode())
 def test_invalid_amount(self):
    for v in [-1,True,"12"]:self.assertRaises(ValueError,parse,fixture(v),PEER)
if __name__=="__main__":unittest.main()
