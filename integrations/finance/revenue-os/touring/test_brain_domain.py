import json,os,sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from brain_domain import catalog,local_qa,strict_json,read_connection,INPUTS,OUTPUTS,VERSION
from international_bootstrap import init
from festival_registry import init as festivals
from berlin_alkis import load as geography
from berlin_leads import load as leads
from test_berlin_alkis import fixture
ROOT=Path(__file__).parent

def scenario():
    return dict(musicians=8,concerts=6,days=9,paid_people=9,nights=8,capacity=150,
                expected_paid_audience=100,fee_per_musician_concert="100",room_per_person_night="40",
                food_per_person_day="25",transport_total="1500",other_costs="900",
                venue_cost_per_concert="200",ticket_price="20",ticket_fee_fraction="0.05",
                tax_reserve_fraction="0",ticket_share_fraction="1")

class DomainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.db=Path(cls.temp.name)/"test.sqlite3"
        with closing(sqlite3.connect(cls.db)) as c:
            init(c)
            festivals(c,json.loads((ROOT/"festival_seed.json").read_text()))
            cls.snapshot=geography(c,*fixture(),"2026-12-14")["snapshot"]
            leads(c,json.loads((ROOT/"seed.json").read_text()),
                  json.loads((ROOT/"berlin_lead_links.json").read_text()),cls.snapshot)
            c.execute("UPDATE itbs_festival_approach SET owner_notes='PRIVATE_TEST_SENTINEL' WHERE festival_id='mosel'")
            c.commit()
        os.chmod(cls.db,0o600)
    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
    def test_catalog_draft(self):
        c=catalog()
        self.assertFalse(c["registration_authorized"]);self.assertFalse(c["execution_authorized"])
        self.assertEqual(len(c["tools"]),4);self.assertEqual(len(c["skills"]),4);self.assertEqual(len(c["resources"]),8)
        for t,s in zip(c["tools"],c["skills"]):
            self.assertEqual(t["status"],"draft")
            self.assertEqual(s["status"],"draft")
            self.assertTrue(t["approval_required"])
            self.assertTrue(s["entrypoint"].startswith("disabled:"))
            self.assertEqual(s["required_tools"],[t["id"]])
            self.assertEqual(s["required_permissions"],t["effects"])
            self.assertEqual(t["input_schema"],s["input_schema"])
            self.assertEqual(t["output_schema"],s["output_schema"])
    def test_catalog_effects(self):
        for t in catalog()["tools"]:
            expected=["pure"] if t["id"].endswith(".budget_eur") else ["read"]
            self.assertEqual(t["effects"],expected)
        for r in catalog()["resources"]:
            self.assertFalse(r["network_required"]);self.assertFalse(r["gpu_required"])
    def test_snapshot(self):
        r=local_qa("snapshot",{},self.db)
        self.assertEqual(r["counts"]["market_profiles"],134)
        self.assertEqual(r["counts"]["geographic_boundaries"],109)
        self.assertEqual(r["counts"]["organizations"],14)
        self.assertEqual(r["counts"]["festivals"],22)
        self.assertEqual(r["counts"]["concert_series"],1)
        self.assertEqual(r["counts"]["confirmed_opportunities"],0)
        self.assertEqual(r["research_cells"],{"pending":60,"in_review":12,"reviewed":0})
        self.assertEqual(r["counts"]["venue_records"],0)
        self.assertEqual(r["scope"],"local_staging_records_not_market_census")
    def test_festival_profile_privacy_and_sources(self):
        r=local_qa("festival_profile",{"festival_id":"mosel"},self.db)
        self.assertEqual(r["festival_id"],"mosel")
        self.assertEqual(r["strategy_state"],"draft")
        self.assertIn("locator",r["source"]);self.assertIn("observed_at",r["source"])
        self.assertNotIn("PRIVATE_TEST_SENTINEL",json.dumps(r))
        self.assertNotIn("owner_notes",r);self.assertNotIn("booking_channel",r)
        self.assertIsNone(r["editions"][0]["application_deadline"])
    def test_unknown_festival(self):
        with self.assertRaises(ValueError):local_qa("festival_profile",{"festival_id":"unknown"},self.db)
    def test_query_arguments(self):
        for args in ({"festival_id":"mosel' OR 1=1"},{"festival_id":"mosel","db":"/tmp/test"},{"festival_id":True}):
            with self.assertRaises(ValueError):local_qa("festival_profile",args,self.db)
        with self.assertRaises(ValueError):local_qa("snapshot",{"sql":"SELECT 1"},self.db)
    def test_queue_is_preview(self):
        a=local_qa("research_queue",{"snapshot":self.snapshot,"limit":5},self.db)
        b=local_qa("research_queue",{"snapshot":self.snapshot,"limit":5},self.db)
        self.assertEqual(a,b);self.assertEqual(len(a["items"]),5);self.assertEqual(a["remaining"],67)
        self.assertTrue(all(x["state"]=="in_review" for x in a["items"]))
        self.assertEqual(a["scope"],"read_only_preview_no_claim_or_execution")
    def test_queue_rejects_bad_snapshot_and_limit(self):
        for args in ({"snapshot":"0"*64,"limit":5},{"snapshot":self.snapshot,"limit":51},{"snapshot":self.snapshot,"limit":True}):
            with self.assertRaises(ValueError):local_qa("research_queue",args,self.db)
    def test_database_readonly(self):
        with read_connection(self.db) as c:
            with self.assertRaises(sqlite3.OperationalError):
                c.execute("DELETE FROM organization")
    @unittest.skipIf(os.name=="nt","POSIX permissions only")
    def test_insecure_database_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"db.sqlite3"
            p.touch(mode=0o644);p.chmod(0o644)
            with self.assertRaises(ValueError):
                with read_connection(p):pass
    def test_exact_budget(self):
        r=local_qa("budget_eur",scenario())
        self.assertEqual(r["currency"],"EUR")
        self.assertEqual(r["cost"],"13305")
        self.assertEqual(r["break_even_audience_per_concert"],117)
        self.assertEqual(r["expected"]["balance"],"-1905.00")
        self.assertEqual(r["downside_half_expected"]["balance"],"-7605.00")
        self.assertEqual(r["zero_ticket_sales"]["balance"],"-13305.00")
    def test_budget_not_double_counting_assumed_guarantee(self):
        a=scenario();a.update(ticket_price="0",guaranteed_fee_total="13305")
        r=local_qa("budget_eur",a)
        self.assertEqual(r["break_even_audience_per_concert"],0)
        self.assertTrue(r["feasible_at_capacity"])
        self.assertEqual(r["scope"],"scenario_only_no_financial_commitment")
        self.assertIn("independently verified",r["assumptions"])
    def test_bad_budget(self):
        for field,v in (("musicians",True),("ticket_price",20.0),("ticket_price","1e9"),("ticket_price","-1"),
                        ("ticket_fee_fraction","1.1"),("nights",10),("expected_paid_audience",151),("ticket_price","NaN")):
            a=scenario();a[field]=v
            with self.subTest(field=field,value=v),self.assertRaises(ValueError):local_qa("budget_eur",a)
    def test_strict_json(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}'):
            with self.assertRaises(ValueError):strict_json(raw)
    def test_no_database_mutation(self):
        before=self.db.read_bytes()
        local_qa("snapshot",{},self.db)
        local_qa("festival_profile",{"festival_id":"mosel"},self.db)
        local_qa("research_queue",{"snapshot":self.snapshot,"limit":50},self.db)
        self.assertEqual(self.db.read_bytes(),before)
if __name__=="__main__":unittest.main()
