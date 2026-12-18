import tempfile,unittest,hashlib
from pathlib import Path
from registry import connect,SCHEMA
from international import INTERNATIONAL_SCHEMA
from qualification import SCHEMA_Q,seed
from domain import *
from music_foundations import SCHEMA_M,seed_routes
from proposal_desk import SCHEMA_P
class DomainTests(unittest.TestCase):
 def setUp(self):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.db=Path(t.name)/'db.sqlite3'
    with closing(connect(self.db)) as c:c.executescript(SCHEMA+INTERNATIONAL_SCHEMA+SCHEMA_Q+SCHEMA_M+SCHEMA_P);seed(c);seed_routes(c)
 def test_catalog_disabled(self):
    r=catalog();self.assertFalse(r['registration_authorized']);self.assertFalse(r['execution_authorized']);self.assertEqual(len(r['tools']),7)
    self.assertTrue(all(x['approval_required'] for x in r['tools']))
 def test_snapshot_read_only(self):
    sha=hashlib.sha256(self.db.read_bytes()).hexdigest();r=local_qa('snapshot',{},self.db);self.assertEqual(r['donor_signals'],12)
    self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),sha)
 def test_programme_limit(self):
    self.assertEqual(len(local_qa('programmes',{'limit':2},self.db)['items']),2)
 def test_args(self):
    for a in ({'limit':51},{'limit':True},{'limit':1,'sql':'DROP TABLE entity'}):self.assertRaises(ValueError,local_qa,'research_queue',a,self.db)
 def test_new_ops_read_only(self):
    before=hashlib.sha256(self.db.read_bytes()).hexdigest();self.assertEqual(len(local_qa('funding_routes',{'as_of':'2026-12-18'},self.db)['items']),5);self.assertEqual(len(local_qa('candidate_research',{'lane':'bg_donor_signals','limit':2},self.db)['items']),2);self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),before)
 def test_proposal_summaries(self):
    before=hashlib.sha256(self.db.read_bytes()).hexdigest();r=local_qa('proposal_summaries',{'as_of':'2026-12-18'},self.db);self.assertEqual(len(r['items']),3);self.assertTrue(all(not x['ready_for_manual_handoff'] for x in r['items']));self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),before)
 def test_json(self):
    self.assertRaises(ValueError,strict_json,b'{"a":1,"a":2}');self.assertRaises(ValueError,strict_json,b'{"a":NaN}')
if __name__=='__main__':unittest.main()
