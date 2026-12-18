import unittest
from owner_review import *
def example():
    p={"route":"x","route_status":"announced","route_decision":"conditional","route_checked_on":"2026-12-18","route_expires_on":"2027-01-01","body":"draft"}
    return {"packet":p,"sha256":digest(p)}
class Tests(unittest.TestCase):
 def setUp(self):
    self.c=connect(":memory:");self.addCleanup(self.c.close);self.c.executescript(SCHEMA_R);self.p=example();self.now=datetime(2026,12,18,tzinfo=timezone.utc)
 def append(self,decision="reviewed"):
    return append(self.c,self.p,decision,"test",self.now,decision.upper()+" "+self.p["sha256"])
 def test_default_pending(self):
    self.assertEqual(status(self.c,self.p,self.now)["review_state"],"pending")
 def test_review_not_send(self):
    self.append();r=status(self.c,self.p,self.now);self.assertEqual(r["review_state"],"reviewed");self.assertFalse(r["send_authorized"])
 def test_exact_confirmation(self):
    self.assertRaises(ValueError,append,self.c,self.p,"reviewed","test",self.now,"yes")
 def test_modified_packet(self):
    self.append();self.p["packet"]["body"]="changed";self.p["sha256"]=digest(self.p["packet"]);self.assertEqual(status(self.c,self.p,self.now)["review_state"],"changed")
 def test_expiry(self):
    self.append();self.assertEqual(status(self.c,self.p,self.now+timedelta(days=1))["review_state"],"expired")
 def test_withdrawal(self):
    self.append();self.append("withdrawn");self.assertEqual(status(self.c,self.p,self.now)["review_state"],"withdrawn")
 def test_no_mutation(self):
    self.append();self.assertRaises(sqlite3.IntegrityError,self.c.execute,"DELETE FROM owner_review_event")
 def test_stale_route(self):
    self.assertRaises(ValueError,append,self.c,self.p,"reviewed","test",self.now+timedelta(days=30),"REVIEWED "+self.p["sha256"])
 def test_corrupted_hash(self):
    self.p["packet"]["body"]="x";self.assertRaises(ValueError,status,self.c,self.p,self.now)
if __name__=="__main__":unittest.main()
