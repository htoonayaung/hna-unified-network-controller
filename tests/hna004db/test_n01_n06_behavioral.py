import unittest, threading
from datetime import datetime, timezone, timedelta
from uuid import UUID
from hashlib import sha256
from fastapi.testclient import TestClient
from pydantic import ValidationError
from hna.domain import *
from hna.workflow import *
from hna.planner import compute
from hna.api import build_test_app
N=lambda i:UUID(int=i); NOW=datetime(2027,1,1,tzinfo=timezone.utc); MB=1_000_000; ENV=N(99)
A=Actor(id=N(100),environment=ENV,role="requester"); B=Actor(id=N(101),environment=ENV,role="approver")
def link(i,p,a,b,bw=100,metric=10,unres=None):
    return Link(id=N(i),physical_id=N(p),src=N(a),dst=N(b),metric=metric,reservable_bps=bw*MB,
      unreserved_bps=unres or (bw*MB,)*8,state="up",quality="verified",observed_at=NOW)
def snap(links,nodes=(1,2,3,4)):
    return Snapshot(id=N(90),environment=ENV,observed_at=NOW,nodes=tuple(N(i) for i in nodes),links=tuple(links),complete=True)
def diamond():
    ls=[]
    for i,(a,b,bw) in enumerate([(1,2,10),(2,4,10),(1,3,100),(3,4,100)],10):
        ls += [link(i*2,i,a,b,bw), link(i*2+1,i,b,a,bw)]
    return snap(ls)
def req(**kw): return Request(**{"src":N(1),"dst":N(4),"bandwidth_bps":20*MB,**kw})
class N01(unittest.TestCase):
    def test_loop_free_ordered_waypoints(self):
        r=compute(diamond(),req(bandwidth_bps=5*MB,required_nodes=(N(2),N(3))),NOW)
        self.assertEqual(r.status,"NO_FEASIBLE_PATH")  # would need revisit
        r=compute(diamond(),req(bandwidth_bps=5*MB,required_nodes=(N(3),)),NOW)
        self.assertEqual(r.primary.nodes,(N(1),N(3),N(4))); self.assertEqual(len(set(r.primary.nodes)),len(r.primary.nodes))
    def test_parallel_links_distinct(self):
        s=snap([link(10,10,1,4,10,1),link(11,11,1,4,100,5)],nodes=(1,4))
        r=compute(s,req(),NOW); self.assertEqual(r.primary.edge_ids,(N(11),))
    def test_directional(self):
        s=snap([link(10,10,4,1,100)],nodes=(1,4))
        self.assertEqual(compute(s,req(),NOW).status,"NO_FEASIBLE_PATH")
    def test_link_disjoint_backup(self):
        r=compute(diamond(),req(bandwidth_bps=5*MB,backup_mode="link"),NOW)
        phys={e.id:e.physical_id for e in diamond().links}
        self.assertFalse({phys[i] for i in r.primary.edge_ids}&{phys[i] for i in r.backup.edge_ids})
    def test_node_disjoint_backup_direct_link_not_reused(self):
        # GAP PROBE: primary direct 1-4, node mode blocks no intermediates
        s=snap([link(10,10,1,4,100,1),link(11,11,1,2,100,5),link(12,12,2,4,100,5)],nodes=(1,2,4))
        r=compute(s,req(backup_mode="node"),NOW)
        self.assertNotEqual(r.backup.edge_ids,r.primary.edge_ids)
class N02N03(unittest.TestCase):
    def test_invalid(self):
        for kw in ({"bandwidth_bps":0},{"bandwidth_bps":-5},{"setup_priority":6},{"holding_priority":8},{"dst":N(1)}):
            with self.assertRaises(ValidationError): req(**kw)
        with self.assertRaises(DomainError): compute(diamond(),req(dst=N(999)),NOW)
    def test_priority7_only(self):
        ls=[link(10,10,1,4,100,1,unres=(100*MB,)*7+(5*MB,))]
        self.assertEqual(compute(snap(ls,nodes=(1,4)),req(),NOW).status,"NO_FEASIBLE_PATH")
class ApiGuards(unittest.TestCase):
    def setUp(self):
        self.clock=[NOW]
        bk=Backup(environment=ENV,headend=N(1),fingerprint="fp",data=b"x",checksum=sha256(b"x").hexdigest(),restore_verified=True,observed_at=NOW)
        sessions={"a":(A,NOW+timedelta(minutes=10)),"b":(B,NOW+timedelta(minutes=10)),
                  "x":(B.model_copy(update={"environment":N(98)}),NOW+timedelta(minutes=10)),
                  "old":(A,NOW-timedelta(seconds=1))}
        self.c=TestClient(build_test_app(snapshot=diamond(),sessions=sessions,fingerprints={N(1):"fp"},backups={N(1):bk},clock=lambda:self.clock[0]))
        self.payload=req().model_dump(mode="json")
    def plan(self):
        r=self.c.post("/api/v1/plans",json=self.payload,headers={"Authorization":"Bearer a"}); assert r.status_code==200,r.text
        return r.json()
    def test_happy_and_duplicate_concurrent(self):
        p=self.plan(); pid=p["plan"]["id"]; body={"plan_digest":p["plan_digest"]}
        codes=[]
        def go(): codes.append(self.c.post(f"/api/v1/changes/{pid}/approve",json=body,headers={"Authorization":"Bearer b"}).status_code)
        ts=[threading.Thread(target=go) for _ in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(sorted(codes),[200]+[409]*7)
    def test_spoof_crossenv_expired_noexecute(self):
        p=self.plan(); pid=p["plan"]["id"]
        self.assertEqual(self.c.post(f"/api/v1/changes/{pid}/approve",json={"plan_digest":p["plan_digest"],"approver":str(N(101))},headers={"Authorization":"Bearer b"}).status_code,422)
        self.assertEqual(self.c.post(f"/api/v1/changes/{pid}/approve",json={"plan_digest":p["plan_digest"]},headers={"Authorization":"Bearer x"}).status_code,403)
        self.assertEqual(self.c.post("/api/v1/plans",json=self.payload,headers={"Authorization":"Bearer old"}).status_code,401)
        self.assertEqual(self.c.post(f"/api/v1/changes/{pid}/execute",headers={"Authorization":"Bearer b"}).status_code,404)
        # self-approve
        self.assertEqual(self.c.post(f"/api/v1/changes/{pid}/approve",json={"plan_digest":p["plan_digest"]},headers={"Authorization":"Bearer a"}).status_code,403)
    def test_modified_and_expired_plan(self):
        p=self.plan(); pid=p["plan"]["id"]
        self.assertEqual(self.c.post(f"/api/v1/changes/{pid}/approve",json={"plan_digest":"0"*64},headers={"Authorization":"Bearer b"}).status_code,409)
        self.clock[0]=NOW+timedelta(seconds=121)
        self.assertEqual(self.c.post(f"/api/v1/changes/{pid}/approve",json={"plan_digest":p["plan_digest"]},headers={"Authorization":"Bearer b"}).status_code,409)
if __name__=="__main__": unittest.main()
class NodeDisjointRegression(unittest.TestCase):
    def test_direct_primary_no_alternate(self):
        s=snap([link(10,10,1,4,100,1)],nodes=(1,4))
        r=compute(s,req(backup_mode="node"),NOW)
        self.assertEqual(r.backup_status,"NO_FEASIBLE_PATH"); self.assertIsNone(r.backup)
    def test_parallel_physical_distinct_backup(self):
        s=snap([link(10,10,1,4,100,1),link(11,11,1,4,100,5)],nodes=(1,4))
        r=compute(s,req(backup_mode="node"),NOW)
        self.assertEqual(r.backup.edge_ids,(N(11),))
    def test_multihop_node_disjoint(self):
        ls=[link(10,10,1,2),link(11,11,2,4),link(12,12,1,3),link(13,13,3,4)]
        r=compute(snap(ls),req(backup_mode="node"),NOW)
        self.assertFalse(set(r.primary.nodes[1:-1])&set(r.backup.nodes[1:-1]))
        self.assertFalse(set(r.primary.edge_ids)&set(r.backup.edge_ids))
