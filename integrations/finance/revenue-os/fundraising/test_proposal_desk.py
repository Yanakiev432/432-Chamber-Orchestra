import unittest
from proposal_desk import *
from music_foundations import seed_routes
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA+SCHEMA_M+SCHEMA_P);seed_routes(self.c)
 def test_visible(self):
    self.assertRaises(ValueError,checked,b"<script>magic</script>",{"key":"x","anchors":["magic"]})
    self.assertEqual(len(checked(b"<p>Magic</p>",{"key":"x","anchors":["magic"]})),64)
 def test_drafts_blocked(self):
    r=concepts(self.c,"2026-12-18");self.assertEqual(len(r),3)
    self.assertTrue(all(x["project_budget_eur"] is None and not x["submission_authorized"] and not x["ready_for_manual_handoff"] for x in r))
 def test_no_invented_budget(self):
    self.assertTrue(all(x["requested_eur"] is None for x in concepts(self.c,"2026-12-18")))
 def test_expired(self):
    self.assertTrue(all(x["eligibility"]=="unknown" for x in concepts(self.c,"2027-02-01")))
if __name__=="__main__":unittest.main()
