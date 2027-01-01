import unittest, time, os
from app.topology import diamond, r1_r10
from app.cspf import compute_path
from app.parser import parse_tunnels_brief, parse_ospf_te_topology, check_allowlist
from app.workflow import ChangePlan, AuditLog
FX=os.path.join(os.path.dirname(__file__),"..","fixtures")
def fx(n): return open(os.path.join(FX,n)).read()
class CSPF(unittest.TestCase):
    def setUp(self): _,self.links,_=diamond()
    def test_20mbps_avoids_10mbps_p1(self):
        r=compute_path(self.links,"PE1","PE2",20_000_000,7)
        self.assertTrue(r["feasible"]); self.assertEqual(r["path"],["PE1","P2","PE2"])
    def test_5mbps_can_use_either(self):
        self.assertTrue(compute_path(self.links,"PE1","PE2",5_000_000,7)["feasible"])
    def test_infeasible_200mbps(self):
        r=compute_path(self.links,"PE1","PE2",200_000_000,7); self.assertFalse(r["feasible"])
    def test_exclude_p2_forces_infeasible_at_20(self):
        self.assertFalse(compute_path(self.links,"PE1","PE2",20_000_000,7,exclude=["P2"])["feasible"])
    def test_waypoint_p1(self):
        r=compute_path(self.links,"PE1","PE2",5_000_000,7,waypoints=["P1"]); self.assertEqual(r["path"],["PE1","P1","PE2"])
    def test_r1_r10_counts(self):
        d,l,t=r1_r10(); self.assertEqual((len(d),len(t)),(10,6)); self.assertEqual(len({x.physical_link_id for x in l}),18)
class Parser(unittest.TestCase):
    def test_ok(self):
        r=parse_tunnels_brief(fx("tunnels_brief_ok.txt")); self.assertEqual(r.status,"ok"); self.assertEqual(r.items[0]["requested_bps"],20_000_000)
    def test_empty_transit_not_error(self):
        self.assertEqual(parse_tunnels_brief(fx("tunnels_brief_empty_transit.txt")).status,"empty")
    def test_r3r6_error(self):
        self.assertEqual(parse_tunnels_brief(fx("tunnels_brief_r3r6_error.txt")).status,"error")
    def test_te_topology(self):
        r=parse_ospf_te_topology(fx("ospf_te_topology_ok.txt")); self.assertEqual(r.status,"ok"); self.assertEqual(len(r.items),2)
    def test_allowlist(self):
        self.assertTrue(check_allowlist("show mpls traffic-eng tunnels brief"))
        self.assertFalse(check_allowlist("configure terminal")); self.assertFalse(check_allowlist("reload"))
class Workflow(unittest.TestCase):
    def test_approval_hash_and_fingerprint(self):
        p=ChangePlan({"path":["PE1","P2","PE2"]},"fp1"); p.approve("htoo",p.hash)
        self.assertTrue(p.validate_before_execute("fp1"))
        with self.assertRaises(ValueError): p.validate_before_execute("fp-changed")
    def test_wrong_hash(self):
        p=ChangePlan({},"fp")
        with self.assertRaises(ValueError): p.approve("x","deadbeef")
    def test_expiry(self):
        p=ChangePlan({},"fp",ttl=-1)
        with self.assertRaises(ValueError): p.approve("x",p.hash)
    def test_audit_chain_immutable(self):
        a=AuditLog(); a.add("op","plan","x"); a.add("op","approve","y"); self.assertTrue(a.verify())
        a.events[0]["detail"]="tampered"; self.assertFalse(a.verify())
if __name__=="__main__": unittest.main()
