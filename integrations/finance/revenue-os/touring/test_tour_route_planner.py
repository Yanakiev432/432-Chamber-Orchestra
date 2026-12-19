import copy
import unittest
from tour_route_planner import plan
def fixture():
    stops=[{"id":i,"earliest_start_minute":0,"latest_start_minute":500,"service_minutes":60} for i in ("a","b","c")]
    edges=[("home","a",10,100),("home","b",20,200),("home","c",30,300),("a","b",10,100),("a","c",20,500),("b","a",30,500),("b","c",10,100),("c","a",30,500),("c","b",30,500),("a","home",30,300),("b","home",20,200),("c","home",10,100)]
    return {"currency":"EUR","basis":"planning_scenario","origin_utc":"2027-01-01T08:00:00Z","start_id":"home","end_id":"home","start_minute":0,"end_deadline_minute":600,"max_leg_minutes":120,"transfer_buffer_minutes":5,"stops":stops,
      "legs":[{"from":a,"to":b,"travel_minutes":t,"cost_minor":c,"source_ref":"synthetic"} for a,b,t,c in edges]}
class RouteTests(unittest.TestCase):
    def test_exact_cost_and_time(self):
        r=plan(fixture());self.assertEqual(r["orders_evaluated"],6)
        self.assertEqual(r["feasible_orders"],6);self.assertTrue(r["matrix_complete_for_required_arcs"])
        b=r["best"];self.assertEqual(b["order"],["a","b","c"]);self.assertEqual(b["travel_cost_minor"],400)
        self.assertEqual(b["transfer_buffer_total_minutes"],20);self.assertEqual(b["return_utc"],"2027-01-01T12:00:00Z")
    def test_windows_force_other_order(self):
        d=fixture();d["stops"][1]["latest_start_minute"]=30
        self.assertEqual(plan(d)["best"]["order"][0],"b")
    def test_wait(self):
        d=fixture();d["stops"][0]["earliest_start_minute"]=30
        self.assertEqual(plan(d)["best"]["waiting_minutes"],15)
    def test_missing_arcs(self):
        d=fixture();d["legs"]=[l for l in d["legs"] if l["from"]!="home"]
        r=plan(d);self.assertFalse(r["matrix_complete_for_required_arcs"]);self.assertIsNone(r["best"])
        self.assertEqual(r["status"],"NO_FEASIBLE_ORDER_ON_SUPPLIED_MATRIX")
    def test_deadline_and_max_leg(self):
        d=fixture();d["end_deadline_minute"]=239
        self.assertIsNone(plan(d)["best"])
        d=fixture();d["max_leg_minutes"]=9;self.assertIsNone(plan(d)["best"])
    def test_bad_inputs(self):
        for key,value in (("cost_minor",1.5),("travel_minutes",True),("source_ref","")):
            d=fixture();d["legs"][0][key]=value
            with self.assertRaises(ValueError):plan(d)
        d=fixture();d["legs"].append(copy.deepcopy(d["legs"][0]))
        with self.assertRaisesRegex(ValueError,"LEG_ID_CONFLICT"):plan(d)
        d=fixture();d["origin_utc"]="2027-01-01T08:00:00"
        with self.assertRaisesRegex(ValueError,"UTC_ORIGIN"):plan(d)
    def test_distinct_anchors(self):
        d=fixture();d["end_id"]="end"
        for l in d["legs"]:
            if l["to"]=="home":l["to"]="end"
        self.assertEqual(plan(d)["best"]["legs"][-1]["to"],"end")
    def test_no_mutation(self):
        d=fixture();before=copy.deepcopy(d);plan(d);self.assertEqual(d,before)
if __name__=="__main__":unittest.main()
