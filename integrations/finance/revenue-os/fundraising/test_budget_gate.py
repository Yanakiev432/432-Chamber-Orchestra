import unittest
from budget_gate import *
D="2026-12-18"
def cost(amount="100",ref="quote"):
 return {"id":"cost1","label":"Rehearsal","due":"2027-01-02","quantity":2,"unit_eur":amount,"quote_ref":ref}
def receipt(amount="200",state="received",day=D):
 return {"id":"fund1","amount_eur":amount,"date":day,"state":state,"evidence_ref":"receipt"}
class Tests(unittest.TestCase):
 def test_unknown_not_zero(self):
    r=calc([cost(None,None)],[],D);self.assertEqual(r["unknown_cost_lines"],1);self.assertFalse(r["budget_complete"])
 def test_pledge_not_cash(self):
    r=calc([cost()],[receipt(state="pledged")],D);self.assertEqual(r["unfunded_known_cost_eur"],"200.00");self.assertFalse(r["cash_coverage_if_inputs_verified"])
 def test_full_cash(self):
    r=calc([cost("100.01")],[receipt("200.02")],D);self.assertTrue(r["cash_coverage_if_inputs_verified"]);self.assertFalse(r["spend_authorized"])
 def test_future_receipt(self):
    self.assertRaises(ValueError,calc,[cost()],[receipt(day="2027-01-01")],D)
 def test_duplicate(self):
    self.assertRaises(ValueError,calc,[cost(),cost()],[],D)
 def test_empty(self):
    self.assertFalse(calc([],[],D)["budget_complete"])
if __name__=="__main__":unittest.main()
