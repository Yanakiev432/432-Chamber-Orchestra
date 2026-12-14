import json, os, sqlite3, tempfile, unittest
from pathlib import Path
import worker as w

def response(n=51, campaign=w.ID, url=w.URL, published="2017-02-25T21:52:51Z"):
    return {"data":[{"type":"campaign","id":campaign,"attributes":{"patron_count":n,"url":url,"published_at":published}}]}
class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.cfg=self.root/"orchestra.env"
        self.state=self.root/"state"
        w.atomic(self.cfg,"".join(k+"=fixture-"+str(i)+"\n" for i,k in enumerate(w.KEYS)))
    def tearDown(self): self.tmp.cleanup()
    def test_correct_campaign(self):
        self.assertEqual(w.snapshot(response())["patron_count"],51)
    def test_wrong_campaign(self):
        with self.assertRaisesRegex(w.Fault,"CAMPAIGN_MISMATCH"): w.snapshot(response(campaign="17311939"))
    def test_wrong_url(self):
        with self.assertRaisesRegex(w.Fault,"CAMPAIGN_MISMATCH"): w.snapshot(response(url="https://example.org"))
    def test_unpublished(self):
        with self.assertRaisesRegex(w.Fault,"CAMPAIGN_MISMATCH"): w.snapshot(response(published=None))
    def test_invalid_counts(self):
        for n in (None,-1,True,"51",3.1):
            with self.subTest(n=n), self.assertRaisesRegex(w.Fault,"COUNT_INVALID"): w.snapshot(response(n))
    def test_private_mode(self):
        os.chmod(self.cfg,0o644)
        with self.assertRaisesRegex(w.Fault,"UNSAFE_CONFIG_MODE"): w.load(self.cfg)
    def test_daily_upsert(self):
        for n in (51,52): w.run(self.cfg,self.state,call=lambda *a,**k:response(n))
        with sqlite3.connect(self.state/"history.sqlite3") as c:
            self.assertEqual(c.execute("select patron_count from campaign_daily").fetchall(),[(52,)])
        self.assertEqual(json.loads((self.state/"latest.json").read_text())["patron_count"],52)
    def test_failure_retains_last_good(self):
        w.run(self.cfg,self.state,call=lambda *a,**k:response())
        old=(self.state/"latest.json").read_bytes()
        with self.assertRaises(w.Fault): w.run(self.cfg,self.state,call=lambda *a,**k:response(-1))
        self.assertEqual(old,(self.state/"latest.json").read_bytes())
    def test_refresh_only_if_enabled(self):
        calls=[]
        def fake(path,**kwargs):
            calls.append(path)
            raise w.HttpFault(401)
        with self.assertRaises(w.HttpFault): w.run(self.cfg,self.state,call=fake)
        self.assertEqual(calls,["v2/campaigns"])
    def test_refresh_rotates_both(self):
        calls=[]
        def fake(path,**kwargs):
            calls.append(path)
            if path=="token": return {"access_token":"new-access","refresh_token":"new-refresh"}
            if kwargs["token"]=="new-access": return response()
            raise w.HttpFault(401)
        self.assertEqual(w.run(self.cfg,self.state,True,call=fake)["patron_count"],51)
        self.assertEqual(calls,["v2/campaigns","token","v2/campaigns"])
        vals=w.load(self.cfg)
        self.assertEqual(vals[w.KEYS[2]],"new-access")
        self.assertEqual(vals[w.KEYS[3]],"new-refresh")
    def test_no_refresh_for_forbidden(self):
        def fake(path,**kwargs):
            self.assertEqual(path,"v2/campaigns")
            raise w.HttpFault(403)
        with self.assertRaises(w.HttpFault): w.run(self.cfg,self.state,True,call=fake)
    def test_malformed_refresh_does_not_replace_config(self):
        old=self.cfg.read_bytes()
        with self.assertRaisesRegex(w.Fault,"REFRESH_RESPONSE"):
            w.refresh(self.cfg,w.load(self.cfg),lambda *a,**k:{"access_token":"new"})
        self.assertEqual(old,self.cfg.read_bytes())
    def test_access_only_config(self):
        w.atomic(self.cfg,"PATREON_CLIENT_ID=fixture-id\nPATREON_ACCESS_TOKEN=fixture-token\n")
        self.assertEqual(w.run(self.cfg,self.state,call=lambda *a,**k:response())["patron_count"],51)
    def test_access_only_refresh_rejected(self):
        w.atomic(self.cfg,"PATREON_CLIENT_ID=fixture-id\nPATREON_ACCESS_TOKEN=fixture-token\n")
        with self.assertRaisesRegex(w.Fault,"CONFIG_INCOMPLETE"):
            w.run(self.cfg,self.state,True,call=lambda *a,**k:self.fail("network call before full config"))
if __name__=="__main__": unittest.main()
