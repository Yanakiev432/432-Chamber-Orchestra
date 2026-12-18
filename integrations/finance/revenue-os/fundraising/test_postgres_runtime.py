import unittest
from postgres_runtime import *
class Tests(unittest.TestCase):
 def test_invalid_args(self):
    for op,a in [('snapshot',{'sql':'SELECT 1'}),('research_queue',{'limit':True}),('candidate_research',{'lane':'other','limit':1}),('funding_routes',{'as_of':"2026-12-18' OR 1=1"}),('daily_status',{} )]:
        self.assertRaises(ValueError,dispatch,lambda q:self.fail("SQL"),op,a)
 def test_unknown_view(self):
    self.assertRaises(ValueError,rows,None,"entity")
 def test_snapshot(self):
    self.assertEqual(dispatch(lambda q:'[{"identifiers":1}]',"snapshot",{})["scope"],SCOPE)
 def test_stale(self):
    r={"route_id":"x","checked_on":"2026-12-01","expires_on":"2026-12-10","deadline":"2026-12-12","call_state":"announced","decision":"conditional"}
    x=routes(lambda q:json.dumps([r]),"2026-12-18")[0]
    self.assertEqual(x["decision"],"unknown");self.assertEqual(x["call_state"],"closed");self.assertFalse(x["qualified"])
if __name__=="__main__":unittest.main()
