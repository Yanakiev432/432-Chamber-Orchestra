import unittest,json
from brevo_preflight import *
class Tests(unittest.TestCase):
 def test_summary(self):
    a={"email":"secret@example.org","marketingAutomation":{"key":"SECRET"},"planVerticals":[{"planCategory":"CRM","planType":"free","status":"active"}]}
    r=summarize(a,{"count":7,"lists":[{"name":x} for x in LISTS]},{"items":[{"name":"PRIVATE"}],"count":1})
    self.assertTrue(r["crm_free_verified"]);self.assertTrue(r["all_canonical_lists_unique"])
    self.assertNotIn("SECRET",json.dumps(r));self.assertNotIn("PRIVATE",json.dumps(r));self.assertFalse(r["outreach_authorized"])
 def test_unknown_plan(self):
    self.assertFalse(summarize({},{"lists":[]},{"items":[]})["crm_free_verified"])
 def test_duplicates(self):
    self.assertFalse(summarize({},{"count":2,"lists":[{"name":LISTS[0]}]*2},{"items":[]})["all_canonical_lists_unique"])
 def test_reject_write_path(self):
    self.assertRaises(ValueError,get,"x","/smtp/email")
if __name__=="__main__":unittest.main()
