import json, os, time, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from .topology import all_mock
from .models import to_dict
from .cspf import compute_path
from .workflow import AuditLog, ChangePlan
DEVICES,LINKS,TUNNELS=all_mock(); AUDIT=AuditLog(); PLANS={}
# Auth (sandbox): token from env HNA_TOKEN; if unset, auth disabled with warning. MFA required in real deployment (blueprint v0.2).
# Session timeout 30m, login rate-limit 5/min/IP.
SESSIONS={}; ATTEMPTS={}
def rate_ok(ip):
    now=time.time(); ATTEMPTS[ip]=[t for t in ATTEMPTS.get(ip,[]) if now-t<60]
    if len(ATTEMPTS[ip])>=5: return False
    ATTEMPTS[ip].append(now); return True
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _json(self,obj,code=200):
        b=json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def _auth(self):
        tok=os.environ.get("HNA_TOKEN")
        if not tok: return True
        s=self.headers.get("X-Session","")
        return s in SESSIONS and time.time()-SESSIONS[s]<1800
    def do_GET(self):
        p=urlparse(self.path).path
        if p=="/api/v1/health": return self._json({"status":"ok","mode":"sample","auth_enabled":bool(os.environ.get("HNA_TOKEN"))})
        if p in ("/","/index.html"):
            f=os.path.join(os.path.dirname(__file__),"..","frontend","index.html")
            b=open(f,"rb").read(); self.send_response(200); self.send_header("Content-Type","text/html"); self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b); return
        if not self._auth(): return self._json({"error":"unauthorized"},401)
        if p=="/api/v1/devices": return self._json([to_dict(d) for d in DEVICES])
        if p=="/api/v1/topology": return self._json({"mode":"sample","links":[to_dict(l) for l in LINKS]})
        if p=="/api/v1/tunnels": return self._json([to_dict(t) for t in TUNNELS])
        if p=="/api/v1/audit": return self._json({"events":AUDIT.events,"chain_valid":AUDIT.verify()})
        return self._json({"error":"not found"},404)
    def do_POST(self):
        p=urlparse(self.path).path; body=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
        if p=="/api/v1/login":
            if not rate_ok(self.client_address[0]): return self._json({"error":"rate limited"},429)
            if body.get("token")==os.environ.get("HNA_TOKEN") and os.environ.get("HNA_TOKEN"):
                s=secrets.token_hex(16); SESSIONS[s]=time.time(); AUDIT.add("operator","login","ok"); return self._json({"session":s,"expires_in":1800})
            return self._json({"error":"bad credentials"},401)
        if not self._auth(): return self._json({"error":"unauthorized"},401)
        if p=="/api/v1/plans":  # dry-run only, never mutates a router
            r=compute_path(LINKS,body["src"],body["dst"],int(body.get("bandwidth_bps",0)),int(body.get("priority",7)),
                           body.get("waypoints"),body.get("exclude"),int(body.get("affinity_mask",0)),body.get("affinity_mode","exclude-any"))
            plan=ChangePlan(r,body.get("config_fingerprint","sandbox")); PLANS[plan.hash]=plan
            AUDIT.add("operator","plan_dry_run",str(r.get("path")))
            return self._json({"plan":r,"plan_hash":plan.hash,"state":plan.state,"expires":plan.expires})
        if p.startswith("/api/v1/plans/") and p.endswith("/approve"):
            h=p.split("/")[4]; plan=PLANS.get(h)
            if not plan: return self._json({"error":"unknown plan"},404)
            try: plan.approve(body.get("approver","operator"),h)
            except ValueError as e: return self._json({"error":str(e)},400)
            AUDIT.add(body.get("approver","operator"),"approve",h); return self._json({"state":plan.state})
        return self._json({"error":"not found"},404)
def main():
    port=int(os.environ.get("PORT","8080")); print(f"HNA sandbox http://127.0.0.1:{port}  (sample data, no device access)")
    ThreadingHTTPServer(("127.0.0.1",port),H).serve_forever()
if __name__=="__main__": main()
