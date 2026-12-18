import unittest,tempfile
from deploy_owner import *
class Tests(unittest.TestCase):
 def test_existing(self):
    for k in ("target_exists","roles_exist"):
        r={"server":180004,"admin":True,"local":True,"database":"postgres","target_exists":False,"roles_exist":False};r[k]=True
        self.assertRaises(ValueError,preflight,lambda *a:json.dumps(r))
 def test_nonlocal(self):
    r={"server":180004,"admin":True,"local":False,"database":"postgres","target_exists":False,"roles_exist":False}
    self.assertRaises(ValueError,preflight,lambda *a:json.dumps(r))
 def test_invalid_digest_table(self):
    self.assertRaises(ValueError,digest_query,"other;DROP TABLE x")
if __name__=="__main__":unittest.main()
