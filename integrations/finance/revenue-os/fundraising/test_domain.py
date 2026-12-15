import tempfile,unittest,hashlib
from pathlib import Path
from registry import connect,SCHEMA
from international import INTERNATIONAL_SCHEMA
from qualification import SCHEMA_Q,seed
from domain import *
class DomainTests(unittest.TestCase):
 def setUp(self):
    t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.db=Path(t.name)/'db.sqlite3'
    with closing(connect(self.db)) as c:c.executescript(SCHEMA+INTERNATIONAL_SCHEMA+SCHEMA_Q);seed(c)
 def test_catalog_disabled(self):
    r=catalog();self.assertFalse(r['registration_authorized']);self.assertFalse(r['execution_authorized']);self.assertEqual(len(r['tools']),3)
    self.assertTrue(all(x['approval_required'] for x in r['tools']))
 def test_snapshot_read_only(self):
    sha=hashlib.sha256(self.db.read_bytes()).hexdigest();r=local_qa('snapshot',{},self.db);self.assertEqual(r['donor_signals'],12)
    self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),sha)
 def test_programme_limit(self):
    self.assertEqual(len(local_qa('programmes',{'limit':2},self.db)['items']),2)
 def test_args(self):
    for a in ({'limit':51},{'limit':True},{'limit':1,'sql':'DROP TABLE entity'}):self.assertRaises(ValueError,local_qa,'research_queue',a,self.db)
 def test_json(self):
    self.assertRaises(ValueError,strict_json,b'{"a":1,"a":2}');self.assertRaises(ValueError,strict_json,b'{"a":NaN}')
if __name__=='__main__':unittest.main()
