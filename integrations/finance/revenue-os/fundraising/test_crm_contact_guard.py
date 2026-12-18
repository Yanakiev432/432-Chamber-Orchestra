import unittest,json
from crm_contact_guard import *
INV={"count":1,"lists":[{"id":7,"name":"07 Do Not Contact"}]}
def contact(**kw):return {"emailBlacklisted":False,"listIds":[1],"listUnsubscribed":[],"email":"private@example.org"}|kw
class Tests(unittest.TestCase):
 def test_dnc(self):
    self.assertEqual(evaluate(INV,contact(listIds=[7]))["suppression"],"blocked_or_review_required")
 def test_blacklist(self):
    self.assertEqual(evaluate(INV,contact(emailBlacklisted=True))["suppression"],"blocked_or_review_required")
 def test_unsubscribed(self):
    self.assertEqual(evaluate(INV,contact(listUnsubscribed=[1]))["suppression"],"blocked_or_review_required")
 def test_missing(self):
    d=contact();del d["listUnsubscribed"];self.assertEqual(evaluate(INV,d)["suppression"],"unknown")
 def test_not_found(self):
    self.assertEqual(evaluate(INV,None)["suppression"],"unknown")
 def test_good_not_authority(self):
    r=evaluate(INV,contact());self.assertEqual(r["suppression"],"no_block_in_checked_fields");self.assertFalse(r["send_authorized"]);self.assertNotIn("private@",json.dumps(r))
 def test_partial_inventory(self):
    self.assertEqual(evaluate(INV|{"count":2},contact())["suppression"],"unknown")
 def test_consent_group(self):
    self.assertEqual(evaluate(INV,contact(consentGroups=[{"id":1}]))["suppression"],"unknown")
if __name__=="__main__":unittest.main()
