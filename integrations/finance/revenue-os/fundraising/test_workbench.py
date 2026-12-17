import unittest
from registry import connect,SCHEMA
from qualification import SCHEMA_Q,seed
from music_foundations import SCHEMA_M,seed_routes
from workbench import *
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA+SCHEMA_Q+SCHEMA_M);seed(self.c);seed_routes(self.c)
 def test_donors(self):
    r=candidates(self.c,"bg_donor_signals",50);self.assertEqual(len(r),12);self.assertTrue(all(not x["qualified"] and x["source_url"].startswith("https://") for x in r))
 def test_limits(self):
    for lane,limit in (("bad",1),("bg_corporate",51),("bg_corporate",True)):self.assertRaises(ValueError,candidates,self.c,lane,limit)
 def test_routes(self):
    self.assertTrue(all(not x["qualified"] for x in routes(self.c,"2026-12-18")));self.assertRaises(ValueError,routes,self.c,"20261218")
if __name__=="__main__":unittest.main()
