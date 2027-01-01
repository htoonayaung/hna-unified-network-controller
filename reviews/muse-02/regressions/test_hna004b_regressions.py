"""HNA-004B regression contract (Nora, Muse-02) — N01..N13.

Asserts REQUIRED behaviour. Against historical sandbox most FAIL (expected,
documented in README.md); against future implementation all must PASS.
HIGH N01-N06 = mandatory pre-P1 gate. Run:
  python3 -m unittest reviews.muse-02.regressions... (path has dashes; use discover)
  python3 -m unittest discover -s reviews/muse-02/regressions -v
Sandbox location: repo sandbox/ (override HNA_SANDBOX env for local runs).
"""
import os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
SB = Path(os.environ.get("HNA_SANDBOX", ROOT / "sandbox"))
sys.path.insert(0, str(SB))
from app.cspf import compute_path
from app.topology import diamond
from app.workflow import ChangePlan, AuditLog
from app.parser import parse_tunnels_brief, parse_ospf_te_topology
MB = 1_000_000
_, LINKS, _ = diamond()

class HighGate(unittest.TestCase):
    def test_N01_waypoint_loop_rejected(self):  # H1
        r = compute_path(LINKS, "PE1", "PE2", 5*MB, 7, waypoints=["P1", "P2"])
        self.assertTrue(not r["feasible"] or len(r["path"]) == len(set(r["path"])),
                        f"loop path returned: {r['path']}")
    def test_N02_none_endpoint_rejected(self):  # H2
        with self.assertRaises((ValueError, TypeError)):
            compute_path(LINKS, None, None, 5*MB, 7)
    def test_N02_negative_bandwidth_rejected(self):  # H3
        with self.assertRaises((ValueError, TypeError)):
            compute_path(LINKS, "PE1", "PE2", -5*MB, 7)
    def test_N02_priority_out_of_range_rejected(self):  # H4
        for p in (-1, 8):
            with self.subTest(priority=p), self.assertRaises((ValueError, TypeError)):
                compute_path(LINKS, "PE1", "PE2", 5*MB, p)
    def test_N03_no_preemption(self):  # H5: band7 full, prio0 must not use it
        links = [type(l)(**{**l.__dict__, "unreserved_bps": [100*MB]*7 + [0]}) for l in LINKS]
        r = compute_path(links, "PE1", "PE2", 20*MB, 0)
        self.assertFalse(r["feasible"], "priority 0 used band-7 capacity (preemption)")
    def test_N04_infeasible_plan_not_approvable(self):  # H6a
        plan = {"feasible": False, "path": [], "bandwidth_bps": 200*MB}
        cp = ChangePlan(plan, "fp")
        with self.assertRaises(ValueError):
            cp.approve("approver", cp.hash)
    def test_N05_approver_from_session_not_client(self):  # H6b
        src = (SB / "app/server.py").read_text()
        self.assertNotIn('body.get("approver"', src)
        self.assertNotIn("body.get('approver'", src)
    def test_N06_backup_state_validated_before_approve(self):
        cp = ChangePlan({"feasible": True, "path": ["PE1", "P2", "PE2"]}, "fp")
        self.assertTrue(hasattr(cp, "backup_verified") and cp.backup_verified,
                        "no verified-backup gate before approval")

class MediumLow(unittest.TestCase):
    def test_N07_stale_unresolved_flagged(self):
        links = [type(l)(**{**l.__dict__, "parse_quality": "stale"}) for l in LINKS]
        r = compute_path(links, "PE1", "PE2", 5*MB, 7)
        self.assertFalse(r["feasible"])
    def test_N08_parser_distinguishes_empty_vs_error(self):
        self.assertEqual(parse_tunnels_brief("garbage %%%").status, "error")
        self.assertEqual(parse_ospf_te_topology("garbage").status, "error")
        self.assertEqual(parse_tunnels_brief("Headend Tunnel Tailend State").status, "empty")
    def test_N09_audit_persistence_and_tail_deletion(self):
        a = AuditLog(); a.add("op", "x", "1"); a.add("op", "y", "2")
        a.events.pop()  # tail deletion must be detectable vs anchor
        self.assertFalse(a.verify(), "tail deletion undetected (no anchor)")
    def test_N10_auth_fail_closed(self):
        src = (SB / "app/server.py").read_text()
        self.assertNotIn("auth disabled", src.lower())
    def test_N11_ui_counts_match_data(self):
        html = (SB / "frontend/index.html").read_text()
        self.assertNotIn("const pos=", html)  # static 4-node map vs 14-device data
    def test_N12_docker_localhost_only(self):
        y = (SB / "docker-compose.yml").read_text()
        self.assertIn("127.0.0.1", y)
    def test_N13_no_innerhtml_with_names(self):
        html = (SB / "frontend/index.html").read_text()
        self.assertNotIn("innerHTML", html)

if __name__ == "__main__":
    unittest.main()
