"""Synthetic tests only. No real API key or live provider calls."""
import json, tempfile, threading, unittest
from pathlib import Path
from urllib import request,error
from groq_gateway import Gateway, Fault, MODELS, DEFAULT_MODEL
from agent_server import server

class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.cfg=self.root/"groq.env"
        self.cfg.write_text("GROQ_API_KEY=gsk_synthetic_fixture_not_a_real_key\n")
        self.cfg.chmod(0o600)
        self.calls=[]
        self.g=Gateway(self.root/"state",self.cfg,self.fake)
        self.flag=self.g.state/"free-tier-confirmed"
        self.flag.write_text("owner-confirmed\n")
        self.flag.chmod(0o600)
    def tearDown(self): self.tmp.cleanup()
    def fake(self,key,payload):
        self.calls.append(payload)
        return {"model":payload["model"],"choices":[{"message":{"content":"Примерен аргументиран отговор."},"finish_reason":"stop"}],"usage":{"total_tokens":25}}
    def test_select_model(self):
        model=list(MODELS)[1]
        r=self.g.run("Тестов въпрос",[model],"high")
        self.assertEqual(self.calls[0]["model"],model)
        self.assertEqual(self.calls[0]["reasoning_effort"],"high")
        self.assertEqual(self.calls[0]["max_completion_tokens"],6144)
        self.assertEqual(r["results"][0]["model"],model)
        self.assertIn("аргументиран",r["results"][0]["answer"])
    def test_compare_three(self):
        r=self.g.run("Тест",[ *MODELS ],"medium")
        self.assertEqual([x["model"] for x in r["results"]],list(MODELS))
        self.assertTrue(all(x["status"]=="ok" for x in r["results"]))
        self.assertEqual(len({x["messages"][1]["content"] for x in self.calls}),1)
    def test_reject_unknown_model(self):
        with self.assertRaisesRegex(Fault,"MODEL_INVALID"): self.g.run("test",["other"])
        self.assertFalse(self.calls)
    def test_duplicate_model(self):
        with self.assertRaisesRegex(Fault,"MODEL_INVALID"):self.g.run("test",[DEFAULT_MODEL,DEFAULT_MODEL])
    def test_reject_invalid_effort(self):
        with self.assertRaisesRegex(Fault,"EFFORT_INVALID"):self.g.run("test",[DEFAULT_MODEL],"extreme")
    def test_free_gate(self):
        self.flag.unlink()
        with self.assertRaisesRegex(Fault,"GROQ_NOT_CONFIGURED"):self.g.run("test",[DEFAULT_MODEL])
        self.assertFalse(self.calls)
    def test_private_mode(self):
        self.cfg.chmod(0o644)
        self.assertFalse(self.g.ready())
    def test_quota_persists(self):
        self.g.run("test",[DEFAULT_MODEL])
        other=Gateway(self.g.state,self.cfg,self.fake)
        self.assertEqual(other.usage()["requests_today"],1)
    def test_quota_limit(self):
        import sqlite3,datetime as dt
        from contextlib import closing
        with closing(sqlite3.connect(self.g.db)) as c, c:
            c.executemany("INSERT INTO reservations VALUES(?,?,?,?)",[(dt.datetime.now(dt.timezone.utc).date().isoformat(),0,DEFAULT_MODEL,1)]*60)
        r=self.g.run("test",[DEFAULT_MODEL])
        self.assertEqual(r["results"][0]["error"],"LOCAL_DAILY_LIMIT")
        self.assertFalse(self.calls)
    def test_partial_provider_failure(self):
        def fake(key,payload):
            if payload["model"]==DEFAULT_MODEL:raise Fault("GROQ_HTTP_429")
            return self.fake(key,payload)
        self.g.transport=fake
        r=self.g.run("test",list(MODELS))
        self.assertEqual(r["results"][0]["error"],"GROQ_HTTP_429")
        self.assertEqual([x["status"] for x in r["results"]],["error","ok","ok"])
    def test_model_mismatch(self):
        self.g.transport=lambda k,p:dict(self.fake(k,p),model="wrong")
        self.assertEqual(self.g.run("test",[DEFAULT_MODEL])["results"][0]["error"],"MODEL_MISMATCH")
    def test_truncated_flag(self):
        def fake(k,p):
            d=self.fake(k,p);d["choices"][0]["finish_reason"]="length";return d
        self.g.transport=fake
        self.assertFalse(self.g.run("test",[DEFAULT_MODEL])["results"][0]["complete"])
    def test_qwen_low_uses_instruct(self):
        self.g.run("test",["qwen/qwen3.8-27b"],"low")
        self.assertEqual(self.calls[0]["reasoning_effort"],"none")
    def test_qwen_medium_budget(self):
        self.g.run("test",["qwen/qwen3.8-27b"],"medium")
        self.assertEqual(self.calls[0]["max_completion_tokens"],4096)
    def test_empty_reasoning_budget(self):
        def fake(k,p):
            d=self.fake(k,p)
            d["choices"][0]["message"]["content"]=""
            d["choices"][0]["finish_reason"]="length"
            return d
        self.g.transport=fake
        self.assertEqual(self.g.run("test",[DEFAULT_MODEL])["results"][0]["error"],"REASONING_BUDGET_EXHAUSTED")
    def test_invalid_free_marker(self):
        self.flag.write_text("not confirmed")
        self.assertFalse(self.g.ready())
    def test_no_prompt_or_key_in_quota(self):
        self.g.run("private-marker",[DEFAULT_MODEL])
        self.assertNotIn(b"private-marker",self.g.db.read_bytes())
        self.assertNotIn(b"gsk_synthetic",self.g.db.read_bytes())
    def test_http_boundary_and_utf8(self):
        with server(self.g,0) as s:
            thread=threading.Thread(target=s.serve_forever,daemon=True);thread.start()
            base="http://127.0.0.1:"+str(s.server_port)
            try:
                status=json.load(request.urlopen(base+"/api/status"))
                self.assertTrue(status["ready"]);self.assertNotIn("gsk_",str(status))
                page=request.urlopen(base+"/").read().decode()
                self.assertIn("Сравни трите модела",page)
                payload=json.dumps({"prompt":"Тест","models":[DEFAULT_MODEL],"effort":"medium"}).encode()
                def post(origin,token):
                    return request.urlopen(request.Request(base+"/api/ask",data=payload,headers={"Content-Type":"application/json","Origin":origin,"X-Revenue-CSRF":token}))
                with self.assertRaises(error.HTTPError) as cm:post("https://evil.example",status["csrf"])
                self.assertEqual(cm.exception.code,403);cm.exception.close()
                with self.assertRaises(error.HTTPError) as cm:post(base,"wrong")
                self.assertEqual(cm.exception.code,403);cm.exception.close()
                with self.assertRaises(error.HTTPError) as cm:
                    request.urlopen(request.Request(base+"/api/status",headers={"Host":"evil.example"}))
                self.assertEqual(cm.exception.code,403);cm.exception.close()
                body=json.load(post(base,status["csrf"]))
                self.assertIn("Примерен",body["results"][0]["answer"])
                self.assertEqual(len(self.calls),1)
            finally:s.shutdown();thread.join()
if __name__=="__main__":unittest.main()
