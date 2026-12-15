import unittest
from qualification import *
class QualificationTests(unittest.TestCase):
 def setUp(self):
    self.c=connect(':memory:');self.addCleanup(self.c.close);self.c.executescript(SCHEMA+SCHEMA_Q)
 def test_seed_replay(self):
    seed(self.c);seed(self.c);r=report(self.c);self.assertEqual(r["donor_signals"],12);self.assertEqual(r["verified_eligibility"],0);self.assertEqual(sum(r["programmes"].values()),5)
 def test_unknown_not_zero(self):
    r=assess_fit(dict.fromkeys(DIMENSIONS), "unknown");self.assertIsNone(r["score"]);self.assertEqual(r["action"],"research")
 def test_risk_blocks(self):
    x={k:{"score":5,"evidence_id":"test","reviewed":True} for k in DIMENSIONS}
    self.assertEqual(assess_fit(x,"blocked")["action"],"blocked");self.assertEqual(assess_fit(x,"clear")["score"],25)
    self.assertFalse(assess_fit(x,"clear")["send_authorized"])
 def test_invalid_evidence(self):
    x=dict.fromkeys(DIMENSIONS);x["cultural_fit"]={"score":5,"evidence_id":"","reviewed":True};self.assertRaises(ValueError,assess_fit,x,"clear")
 def test_queue_bound(self):
    self.assertRaises(ValueError,queue,self.c,51)
 def test_url(self):
    self.assertRaises(ValueError,validate_url,"http://example.org")
if __name__=="__main__":unittest.main()
