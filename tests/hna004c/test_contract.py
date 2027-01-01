import unittest
from datetime import datetime,timezone,timedelta
from uuid import UUID
from hashlib import sha256
import importlib.util
from fastapi.testclient import TestClient
from pydantic import ValidationError
from hna.domain import *
from hna.workflow import *
from hna.planner import compute
from hna.api import build_test_app

N=lambda i: UUID(int=i)
NOW=datetime(2027,1,1,tzinfo=timezone.utc)
MB=1_000_000
ENV=N(99)
A=Actor(id=N(100),environment=ENV,role="requester")
B=Actor(id=N(101),environment=ENV,role="approver")
def fixture():
    links=[]
    for i,(a,b,bw) in enumerate([(1,2,10),(2,4,10),(1,3,100),(3,4,100)],10):
        for j,(x,y) in enumerate(((a,b),(b,a))):
            links.append(Link(id=N(i*2+j),physical_id=N(i),src=N(x),dst=N(y),metric=10,
                reservable_bps=bw*MB,unreserved_bps=(bw*MB,)*8,state="up",quality="verified",observed_at=NOW))
    return Snapshot(id=N(90),environment=ENV,observed_at=NOW,nodes=tuple(N(i) for i in range(1,5)),links=tuple(links),complete=True)

def request(**overrides):
    return Request(**{"src":N(1),"dst":N(4),"bandwidth_bps":20*MB,**overrides})

class DomainTests(unittest.TestCase):
    def test_N02_invalid_requests(self):
        for kw in ({"src":None},{"dst":N(1)},{"bandwidth_bps":-1},{"bandwidth_bps":True},{"bandwidth_bps":"20"},{"setup_priority":-1},{"holding_priority":8}):
            with self.subTest(kw=kw),self.assertRaises(ValidationError): request(**kw)
    def test_N02_unknown(self):
        with self.assertRaises(DomainError): validate_snapshot(fixture(),request(dst=N(999)),NOW)
    def test_N03_priority_zero(self):
        with self.assertRaises(ValidationError): request(setup_priority=0)
    def test_N03_band7_only(self):
        e=fixture().links[-1].model_copy(update={"unreserved_bps":(100*MB,)*7+(0,)})
        self.assertFalse(eligible(e,request(),NOW))
    def test_N07_stale_unknown_unresolved(self):
        e=fixture().links[-1]
        for change in ({"quality":"stale"},{"quality":"unresolved"},{"quality":"conflict"},{"observed_at":NOW-timedelta(seconds=121)},{"unreserved_bps":(None,)*8}):
            self.assertFalse(eligible(e.model_copy(update=change),request(),NOW))
    def test_N07_stale_snapshot(self):
        with self.assertRaises(DomainError): validate_snapshot(fixture(),request(),NOW+timedelta(seconds=121))

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.s=fixture()
        self.r=Result(status="FEASIBLE",primary=Candidate(nodes=(N(1),N(3),N(4)),edge_ids=(N(24),N(26)),metric=20))
        self.p=create_plan(A,self.s,request(),self.r,"mock-fp",NOW)
        self.b=Backup(environment=ENV,headend=N(1),fingerprint="mock-fp",data=b"synthetic",checksum=sha256(b"synthetic").hexdigest(),restore_verified=True,observed_at=NOW)
    def run_guard(self,**kw):
        # Stub only for guard unit tests; does not certify planner or API happy path.
        return approve(**{"actor":B,"plan":self.p,"expected_digest":digest(self.p),"snapshot":self.s,"fingerprint":"mock-fp","backup":self.b,"recompute":lambda *args:self.r,"now":NOW,**kw})
    def test_mock_positive(self):
        self.assertEqual(self.run_guard().outcome,"MOCK_APPROVED")
    def test_N04_infeasible(self):
        p=create_plan(A,self.s,request(bandwidth_bps=200*MB),Result(status="NO_FEASIBLE_PATH"),"mock-fp",NOW)
        with self.assertRaisesRegex(DomainError,"not feasible"): self.run_guard(plan=p,expected_digest=digest(p))
    def test_requested_backup_unavailable(self):
        r=self.r.model_copy(update={"backup_status":"NO_FEASIBLE_PATH"})
        p=create_plan(A,self.s,request(backup_mode="link"),r,"mock-fp",NOW)
        with self.assertRaisesRegex(DomainError,"alternate path unavailable"): self.run_guard(plan=p,expected_digest=digest(p))
    def test_N04_digest_expiry(self):
        for kw in ({"expected_digest":"wrong"},{"now":NOW+timedelta(seconds=120)},{"snapshot":self.s.model_copy(update={"id":N(91)})}):
            with self.subTest(kw=kw),self.assertRaises(DomainError): self.run_guard(**kw)
    def test_N05_wrong_actor(self):
        for actor in (A,B.model_copy(update={"id":A.id}),B.model_copy(update={"environment":N(98)})):
            with self.assertRaisesRegex(DomainError,"separate scoped"): self.run_guard(actor=actor)
    def test_N06_backup_missing_corrupt_unverified_or_wrong_scope(self):
        for b in (None,self.b.model_copy(update={"checksum":"corrupt"}),self.b.model_copy(update={"restore_verified":False}),self.b.model_copy(update={"environment":N(98)}),self.b.model_copy(update={"headend":N(2)})):
            with self.assertRaisesRegex(DomainError,"backup required"): self.run_guard(backup=b)
    def test_N06_drift(self):
        for kw in ({"fingerprint":"changed"},{"recompute":lambda *a:Result(status="NO_FEASIBLE_PATH")}):
            with self.assertRaises(DomainError): self.run_guard(**kw)

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(build_test_app(snapshot=fixture(),sessions={"fixture-A":(A,NOW+timedelta(minutes=1)),"fixture-B":(B,NOW+timedelta(minutes=1)),"expired":(A,NOW)},fingerprints={N(1):"mock-fp"},backups={},clock=lambda:NOW))
        self.payload=request().model_dump(mode="json")
        self.auth={"Authorization":"Bearer fixture-A"}
    def test_N10_unauth_and_expired(self):
        for headers in ({},{"Authorization":"Bearer expired"}):
            self.assertEqual(self.client.post("/api/v1/plans",json=self.payload,headers=headers).status_code,401)
    def test_N02_structured_input(self):
        for change in ({"bandwidth_bps":-1},{"dst":self.payload["src"]},{"holding_priority":8},{"dst":str(N(99))}):
            r=self.client.post("/api/v1/plans",json={**self.payload,**change},headers=self.auth)
            self.assertEqual(r.status_code,422)
            self.assertIn("code",r.json())
    def test_N05_spoof(self):
        r=self.client.post(f"/api/v1/changes/{N(1)}/approve",json={"plan_digest":"x","approver":"spoof"},headers={"Authorization":"Bearer fixture-B"})
        self.assertEqual(r.status_code,422)
    def test_no_execute(self):
        self.assertEqual(self.client.post(f"/api/v1/changes/{N(1)}/execute",headers=self.auth).status_code,404)
    def test_fail_closed_startup(self):
        with self.assertRaises(ValueError): build_test_app(snapshot=fixture(),sessions={},fingerprints={},backups={})

@unittest.skipUnless(importlib.util.find_spec("networkx"),"NetworkX absent; independent isolated runtime required")
class PlannerTests(unittest.TestCase):
    def test_N01_ordered_loop(self):
        r=compute(fixture(),request(bandwidth_bps=5*MB,required_nodes=(N(2),N(3))),NOW)
        self.assertEqual(r.status,"NO_FEASIBLE_PATH")
    def test_feasible_bandwidth(self):
        self.assertEqual(compute(fixture(),request(),NOW).primary.nodes,(N(1),N(3),N(4)))
        self.assertEqual(compute(fixture(),request(bandwidth_bps=200*MB),NOW).status,"NO_FEASIBLE_PATH")
    def test_backup_physical(self):
        r=compute(fixture(),request(bandwidth_bps=5*MB,backup_mode="link"),NOW)
        self.assertEqual(r.backup_status,"FEASIBLE")
        physical={e.id:e.physical_id for e in fixture().links}
        self.assertFalse({physical[i] for i in r.primary.edge_ids}&{physical[i] for i in r.backup.edge_ids})
    def test_search_limit(self):
        r=compute(fixture(),request(),NOW,max_candidates=0)
        self.assertEqual(r.status,"SEARCH_LIMIT")
