import unittest
from observations import normalize, Invalid, PATREON, BANDCAMP
H="a"*64
def meta(): return {"sha256":H,"rows":1}
def pat():
    return {"schema":PATREON,"status":"CSV_STRUCTURE_ONLY_SOURCE_AUTHENTICITY_AND_BANK_UNVERIFIED","inputs":{x:meta() for x in ("earnings","payouts","transactions")},"warnings":[],
    "earnings_by_month":[{"month_pt":"2026-11","currency":"USD","gross_earnings":"20.00","net_earnings":"15.00"}],
    "payouts_by_month":[{"month_pt":"2026-12","currency":"USD","finalized_earnings":"15.00","withdrawals_gross":"15.00","payout_fees":"-1.00","sent_to_payout_account":"14.00"}]}
def band():
    return {"schema":BANDCAMP,"status":"RAW_ONLY_NOT_OFFICIAL_PAYOUT_STATEMENT_OR_BANK_VERIFIED","input":meta(),"warnings":["partial"],
      "by_month_currency":[{"month_utc":"2026-11","currency":"EUR","gross_ex_tax":"0.00","reported_sale_net":"0.00","reported_reversal_net":"0.00","bandcamp_reported_payout_received":"20.00","sale_lines":0,"known_sale_net_lines":0,"reversal_lines":0,"payout_lines":1}]}
class Test(unittest.TestCase):
    def test_distinct_stages(self):
        r=normalize(pat(),H);self.assertEqual(len(r["observations"]),6)
        self.assertFalse(r["accounting_ready"]);self.assertFalse(r["public_release_approved"])
        self.assertTrue(all(not x["bank_settlement_verified"] for x in r["observations"]))
        self.assertEqual({x["period"] for x in r["observations"]},{"2026-11","2026-12"})
    def test_payout_only(self):
        r=normalize(band(),H);self.assertEqual([x["metric"] for x in r["observations"]],["reported_payout_received"])
    def test_currency_separate(self):
        p=pat();p["earnings_by_month"].append(dict(p["earnings_by_month"][0],currency="EUR"));r=normalize(p,H);self.assertEqual({x["currency"] for x in r["observations"]},{"USD","EUR"})
    def test_invalid_money(self):
        for x in ("1,23","1 23",1.23,"NaN","1.234",None):
            p=pat();p["earnings_by_month"][0]["net_earnings"]=x
            with self.subTest(x=x),self.assertRaises(Invalid):normalize(p,H)
    def test_missing_input_hash(self):
        p=pat();del p["inputs"]["earnings"]
        with self.assertRaises(Invalid):normalize(p,H)
    def test_no_fake_settlement(self):
        p=pat();p["status"]="BANK_VERIFIED"
        with self.assertRaises(Invalid):normalize(p,H)
    def test_duplicate(self):
        p=pat();p["earnings_by_month"]*=2
        with self.assertRaises(Invalid):normalize(p,H)
    def test_no_free_text_or_identity(self):
        p=pat();p["warnings"]=["private-marker"];p["earnings_by_month"][0]["email"]="private-marker"
        self.assertNotIn("private-marker",str(normalize(p,H)))
    def test_invalid_month(self):
        p=pat();p["earnings_by_month"][0]["month_pt"]="2026-13"
        with self.assertRaises(Invalid):normalize(p,H)
    def test_invalid_cohort(self):
        p=band();p["by_month_currency"][0]["payout_lines"]=-1
        with self.assertRaises(Invalid):normalize(p,H)
if __name__=="__main__":unittest.main()
