"""Loopback-only preview; access via authenticated SSH tunnel, never public bind."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse, json, secrets, hmac
from pathlib import Path
from groq_gateway import Gateway, Fault, MODELS, DEFAULT_MODEL
PAGE=Path(__file__).with_name("agent.html")
def handler(gateway,port):
    csrf=secrets.token_urlsafe(32)
    hosts={f"127.0.0.1:{port}",f"localhost:{port}"}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def respond(self,status,payload,kind="application/json; charset=utf-8"):
            raw=json.dumps(payload,ensure_ascii=False).encode() if kind.startswith("application/json") else payload
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(raw)
        def allowed_host(self):
            if self.headers.get("Host") not in hosts:
                self.respond(403,{"error":"HOST_DENIED"});return False
            return True
        def do_GET(self):
            if not self.allowed_host(): return
            if self.path=="/": self.respond(200,PAGE.read_bytes(),"text/html; charset=utf-8")
            elif self.path=="/api/status":
                self.respond(200,{"ready":gateway.ready(),"models":[{"id":k,"label":v} for k,v in MODELS.items()],"default_model":DEFAULT_MODEL,
                                  "csrf":csrf,"usage":gateway.usage(),"mode":"draft_only_no_internal_data"})
            else:self.respond(404,{"error":"NOT_FOUND"})
        def do_POST(self):
            if not self.allowed_host(): return
            if self.path!="/api/ask":self.respond(404,{"error":"NOT_FOUND"});return
            origin=self.headers.get("Origin","")
            if origin not in {"http://"+host for host in hosts} or origin!="http://"+self.headers.get("Host","") or not hmac.compare_digest(self.headers.get("X-Revenue-CSRF",""),csrf):
                self.respond(403,{"error":"CSRF_DENIED"});return
            try:
                if self.headers.get("Content-Type")!="application/json" or self.headers.get("Transfer-Encoding"): raise ValueError()
                n=int(self.headers.get("Content-Length","0"))
                if not 1<=n<=30000: raise ValueError()
                self.connection.settimeout(10)
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict) or set(data)!={"prompt","models","effort"}: raise ValueError()
                out=gateway.run(data["prompt"],data["models"],data["effort"])
                self.respond(200,out)
            except Fault as ex:self.respond(503 if str(ex).startswith("GROQ_NOT") else 400,{"error":str(ex)})
            except (ValueError,TypeError,OSError):self.respond(400,{"error":"INVALID_REQUEST"})
    return Handler
def server(gateway,port=8766):
    # Bind first so tests may request ephemeral port; then assign exact Host policy.
    httpd=ThreadingHTTPServer(("127.0.0.1",port),BaseHTTPRequestHandler)
    httpd.RequestHandlerClass=handler(gateway,httpd.server_port)
    return httpd
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--state",required=True,type=Path);p.add_argument("--config",required=True,type=Path)
    p.add_argument("--port",default=8766,type=int);a=p.parse_args()
    with server(Gateway(a.state,a.config),a.port) as httpd:
        print("REVENUE_OS_LOOPBACK_READY",httpd.server_port,flush=True)
        httpd.serve_forever()
