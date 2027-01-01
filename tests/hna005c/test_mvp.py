import importlib.util
import unittest
from fastapi.testclient import TestClient
from hna.mvp import build_mvp
from hna.mvp_fixture import rid,REVISION

TOKEN="fixture-token-1234567890_abcdefghijk"
AUTH={"Authorization":"Bearer "+TOKEN}

class MvpTests(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(build_mvp(token=TOKEN))
    def test_public_shell_and_security_headers(self):
        r=self.c.get("/")
        self.assertEqual(r.status_code,200)
        self.assertIn("Controller access",r.text)
        self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])
        self.assertEqual(r.headers["cache-control"],"no-store")
        for path in ("/assets/main.css","/assets/main.js"):
            self.assertEqual(self.c.get(path).status_code,200)
    def test_fail_closed_and_bad_token(self):
        for auth in ({},{"Authorization":"Bearer wrong"},{"Authorization":"Bearer "+"a"*32}):
            self.assertEqual(self.c.get("/api/v1/mvp/state",headers=auth).status_code,401)
        self.assertEqual(TestClient(build_mvp()).get("/api/v1/mvp/state",headers=AUTH).status_code,503)
        with self.assertRaises(ValueError): build_mvp(token="weak")
    def test_fixture_topology_and_intent(self):
        d=self.c.get("/api/v1/mvp/state",headers=AUTH).json()
        self.assertEqual((d["mode"],d["revision"]),("SYNTHETIC",REVISION))
        self.assertEqual(len(d["devices"]),10)
        self.assertEqual(len(d["snapshot"]["links"]),36)
        self.assertEqual(len({x["physical_id"] for x in d["snapshot"]["links"]}),18)
        self.assertEqual(len(d["tunnels"]),5)
        self.assertTrue(all(t["operational_state"]=="NOT_OBSERVED" and t["requested_bps"] is None for t in d["tunnels"]))
        self.assertEqual({(e["src"],e["dst"]) for e in d["snapshot"]["links"]}, {(e["dst"],e["src"]) for e in d["snapshot"]["links"]})
    def test_inspector_and_unknown(self):
        p=self.c.get(f"/api/v1/mvp/devices/{rid(1)}",headers=AUTH).json()
        self.assertEqual(p["device"]["name"],"R1")
        self.assertEqual(len(p["outgoing_links"]),2)
        self.assertEqual(self.c.get(f"/api/v1/mvp/devices/{rid(99)}",headers=AUTH).status_code,404)
    def test_no_operational_api(self):
        self.assertFalse(self.c.get("/health").json()["operational"])
        for p in ("/api/v1/changes/execute","/api/v1/plans","/api/v1/mvp/devices"):
            self.assertEqual(self.c.post(p,headers=AUTH,json={}).status_code,404)
    def test_invalid_preview(self):
        payload={"src":str(rid(1)),"dst":str(rid(10)),"bandwidth_bps":20_000_000}
        for change in ({"bandwidth_bps":-1},{"setup_priority":0},{"dst":str(rid(1))},{"dst":str(rid(99))}):
            r=self.c.post("/api/v1/mvp/preview",json={**payload,**change},headers=AUTH)
            self.assertEqual(r.status_code,422)
    def test_planner_dependency_behavior(self):
        r=self.c.post("/api/v1/mvp/preview",json={"src":str(rid(1)),"dst":str(rid(10)),"bandwidth_bps":20_000_000},headers=AUTH)
        if importlib.util.find_spec("networkx") is None:
            self.assertEqual(r.status_code,503)
            self.assertEqual(r.json()["code"],"PLANNER_UNAVAILABLE")
        else:
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["result"]["status"],"FEASIBLE")
    @unittest.skipUnless(importlib.util.find_spec("networkx"),"Actual NetworkX runtime required")
    def test_actual_preview_disjoint_and_no_path(self):
        body={"src":str(rid(1)),"dst":str(rid(10)),"bandwidth_bps":20_000_000,"backup_mode":"link"}
        r=self.c.post("/api/v1/mvp/preview",json=body,headers=AUTH).json()["result"]
        self.assertEqual((r["status"],r["backup_status"]),("FEASIBLE","FEASIBLE"))
        links=self.c.get("/api/v1/mvp/state",headers=AUTH).json()["snapshot"]["links"]
        p={e["id"]:e["physical_id"] for e in links}
        self.assertFalse({p[i] for i in r["primary"]["edge_ids"]}&{p[i] for i in r["backup"]["edge_ids"]})
        r=self.c.post("/api/v1/mvp/preview",json={**body,"bandwidth_bps":200_000_000},headers=AUTH).json()["result"]
        self.assertEqual(r["status"],"NO_FEASIBLE_PATH")
