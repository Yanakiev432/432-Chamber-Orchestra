import copy
import unittest
from tour_deal_economics import evaluate,stop_result
def stop(mode="minimum_against_share"):
    return {"id":"a","mode":mode,"capacity":200,"paid_audience":100,"ticket_minor":2000,"fee_minor":100000,"share_bps":5000,"ticket_deduction_bps":0,"ticket_deduction_fixed_minor":0,"artist_costs":[{"id":"a-fee","minor":80000}]}
def doc(s):
    return {"currency":"EUR","basis":"hypothetical_scenario","shared_costs":[{"id":"transport","minor":30000}],"stops":[s]}
class DealTests(unittest.TestCase):
    def test_floor_not_additive(self):
        r=evaluate(doc(stop()))["scenarios"]
        self.assertEqual(r["expected"]["artist_income_minor"],100000)
        self.assertEqual(r["full"]["artist_income_minor"],200000)
        self.assertEqual(r["zero"]["balance_minor"],-10000)
    def test_additional_fee(self):
        r=evaluate(doc(stop("additional_fee_plus_share")))["scenarios"]
        self.assertEqual(r["expected"]["artist_income_minor"],200000)
    def test_fixed_fee(self):
        s=stop("fixed_fee");s["share_bps"]=0
        r=evaluate(doc(s))["scenarios"]
        self.assertEqual(r["full"]["artist_income_minor"],r["zero"]["artist_income_minor"])
    def test_deductions(self):
        s=stop("net_receipts_share");s.update(fee_minor=0,ticket_deduction_bps=1000,ticket_deduction_fixed_minor=10000)
        self.assertEqual(stop_result(s,100)["artist_income_minor"],85000)
        self.assertEqual(stop_result(s,0)["artist_income_minor"],0)
    def test_rental(self):
        s=stop("artist_led_rental");s.update(fee_minor=0,share_bps=10000)
        self.assertEqual(evaluate(doc(s))["scenarios"]["expected"]["balance_minor"],90000)
    def test_collection(self):
        s=stop("voluntary_collection");s.update(paid_audience=0,ticket_minor=0,fee_minor=0,share_bps=0)
        self.assertEqual(evaluate(doc(s))["scenarios"]["full"]["artist_income_minor"],0)
        s["fee_minor"]=1
        with self.assertRaisesRegex(ValueError,"DONATION_NOT_GUARANTEE"):evaluate(doc(s))
    def test_free_organizer_funded(self):
        s=stop("organizer_funded_free");s.update(paid_audience=0,ticket_minor=0,share_bps=0)
        self.assertEqual(evaluate(doc(s))["scenarios"]["zero"]["artist_income_minor"],100000)
    def test_duplicate_cost_and_stop(self):
        d=doc(stop());d["stops"][0]["artist_costs"][0]["id"]="transport"
        with self.assertRaisesRegex(ValueError,"DUPLICATE_COST"):evaluate(d)
        d=doc(stop());d["stops"].append(copy.deepcopy(d["stops"][0]))
        with self.assertRaisesRegex(ValueError,"DUPLICATE_STOP"):evaluate(d)
    def test_no_float_or_currency_guess(self):
        d=doc(stop());d["stops"][0]["ticket_minor"]=20.5
        with self.assertRaises(ValueError):evaluate(d)
        d=doc(stop());d["currency"]="CHF"
        with self.assertRaises(ValueError):evaluate(d)
    def test_capacity(self):
        d=doc(stop());d["stops"][0]["paid_audience"]=201
        with self.assertRaisesRegex(ValueError,"CAPACITY"):evaluate(d)
    def test_mixed_stops(self):
        d=doc(stop());b=stop("fixed_fee");b.update(id="b",share_bps=0,fee_minor=200000,artist_costs=[{"id":"b-fee","minor":80000}])
        d["stops"].append(b)
        r=evaluate(d)["scenarios"]["zero"]
        self.assertEqual(r["artist_income_minor"],300000)
        self.assertEqual(r["total_artist_cost_minor"],190000)
        self.assertEqual(r["balance_minor"],110000)
if __name__=="__main__":unittest.main()
