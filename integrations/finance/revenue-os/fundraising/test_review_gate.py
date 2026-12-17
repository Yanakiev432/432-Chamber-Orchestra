import unittest,json
from registry import connect,SCHEMA
from review_gate import *
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA)
    self.subject=("BG","EIK","204925949");self.c.execute("INSERT INTO entity VALUES(?,?,?)",self.subject)
    self.now=datetime(2026,12,18,tzinfo=timezone.utc);self.d={k:None for k in DIMENSIONS}
 def add(self,id,kind,claim,state="verified",observed="2026-12-17T00:00:00+00:00"):
    self.c.execute("INSERT INTO funding_evidence VALUES(?,?,?,?,?,?,?,?,?)",(id,*self.subject,"https://example.org",observed,kind,json.dumps(claim),state))
 def test_no_evidence(self):
    r=reviewed_fit(self.c,self.subject,self.d,None,self.now);self.assertEqual(r["action"],"research");self.assertFalse(r["qualification_authorized"])
 def test_forged(self):
    self.d[DIMENSIONS[0]]="invented";self.assertRaises(ValueError,reviewed_fit,self.c,self.subject,self.d,None,self.now)
 def test_unreviewed(self):
    k=DIMENSIONS[0];self.add("x","fit:"+k,{"score":5,"rationale":"test"},"unreviewed");self.d[k]="x";self.assertRaises(ValueError,reviewed_fit,self.c,self.subject,self.d,None,self.now)
 def test_complete(self):
    for k in DIMENSIONS:self.add(k,"fit:"+k,{"score":4,"rationale":"test"});self.d[k]=k
    self.add("r","risk",{"state":"clear","rationale":"test"})
    r=reviewed_fit(self.c,self.subject,self.d,"r",self.now);self.assertEqual(r["score"],20);self.assertFalse(r["send_authorized"]);self.assertFalse(r["qualification_authorized"])
 def test_stale(self):
    k=DIMENSIONS[0];self.add("x","fit:"+k,{"score":5,"rationale":"test"},observed="2020-01-01T00:00:00+00:00");self.d[k]="x";self.assertRaises(ValueError,reviewed_fit,self.c,self.subject,self.d,None,self.now)
 def test_wrong_kind(self):
    k=DIMENSIONS[0];self.add("x","fit:other",{"score":5,"rationale":"test"});self.d[k]="x";self.assertRaises(ValueError,reviewed_fit,self.c,self.subject,self.d,None,self.now)
if __name__=="__main__":unittest.main()
