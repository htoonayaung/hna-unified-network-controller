import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from hna.polling import (Poller, is_allowed, validate_mgmt_ip, build_ssh_args,
                         parse_section, IncompleteOutput, UnsupportedCommand,
                         write_snapshot_atomic, _Askpass, SshUnavailable)

TED_RAW = """IGP Id: 1.1.1.1, MPLS TE Id: 1.1.1.1
 link[0]: Point-to-point, Nbr IGP Id: 1.1.1.2
  Intf Address: 10.10.10.1, Nbr Intf Address: 10.10.10.2
  TE metric: 10, IGP metric: 10
  physical_bw: 100000 (kbps), max_reservable_bw_global: 75000 (kbps)
  max_reservable_bw_sub: 0 (kbps)
  bw[0]: 0 75000 0
  bw[1]: 0 75000 0
  bw[2]: 0 75000 0
  bw[3]: 0 75000 0
  bw[4]: 0 75000 0
  bw[5]: 0 75000 0
  bw[6]: 0 75000 0
  bw[7]: 0 75000 0
  SRLGs: None
IGP Id: 1.1.1.2, MPLS TE Id: 1.1.1.2
 link[0]: Point-to-point, Nbr IGP Id: 1.1.1.1
  Intf Address: 10.10.10.2, Nbr Intf Address: 10.10.10.1
  TE metric: 10, IGP metric: 10
  physical_bw: 100000 (kbps), max_reservable_bw_global: 75000 (kbps)
  max_reservable_bw_sub: 0 (kbps)
  bw[0]: 0 75000 0
  bw[1]: 0 75000 0
  bw[2]: 0 75000 0
  bw[3]: 0 75000 0
  bw[4]: 0 75000 0
  bw[5]: 0 75000 0
  bw[6]: 0 75000 0
  bw[7]: 0 75000 0
  SRLGs: None
"""

class SecurePipeline(unittest.TestCase):
    def test_exact_allowlist(self):
        self.assertTrue(is_allowed("show version"))
        for bad in ["show version | include x", "show version extra", "show  version",
                    "terminal length 0", "configure terminal", "show run", ""]:
            self.assertFalse(is_allowed(bad), bad)
    def test_ip_allowlist(self):
        self.assertEqual(validate_mgmt_ip("172.31.250.10"), "172.31.250.10")
        for bad in ["172.31.250.11", "10.0.44.2", "192.168.100.57", "172.31.250.1;id"]:
            with self.assertRaises(ValueError): validate_mgmt_ip(bad)
    def test_pinned_hostkey_args(self):
        with tempfile.TemporaryDirectory() as d:
            kh = os.path.join(d, "known_hosts")
            with open(kh, "w") as f: f.write("172.31.250.1 ssh-rsa AAAATEST\n")
            args = build_ssh_args("172.31.250.1", "u", kh)
            joined = " ".join(args)
            self.assertIn("StrictHostKeyChecking=yes", joined)
            self.assertNotIn("StrictHostKeyChecking=no", joined)
            self.assertNotIn("UserKnownHostsFile=/dev/null", joined)
            self.assertIn(f"UserKnownHostsFile={kh}", joined)
            with self.assertRaises(SshUnavailable):
                build_ssh_args("172.31.250.2", "u", kh)  # not pinned
            with self.assertRaises(SshUnavailable):
                build_ssh_args("172.31.250.1", "u", None)
    def test_askpass_private_and_cleaned(self):
        with _Askpass("secret") as ask:
            self.assertNotEqual(ask.path, "/tmp/hna_askpass.sh")
            self.assertEqual(oct(os.stat(ask.dir).st_mode)[-3:], "700")
            self.assertEqual(oct(os.stat(ask.path).st_mode)[-3:], "700")
            path, d = ask.path, ask.dir
        self.assertFalse(os.path.exists(path)); self.assertFalse(os.path.exists(d))
    def test_ted_integrated_complete(self):
        ted = parse_section("ted", TED_RAW)
        self.assertEqual(ted["directed_link_count"], 2)
        self.assertEqual(ted["physical_link_count"], 1)
        self.assertEqual(ted["directed_links"][0]["unreserved_bw_global_bps"][7], 75000000)
    def test_ted_truncated_rejected(self):
        truncated = TED_RAW[:TED_RAW.index("bw[6]")]  # cut mid-link
        with self.assertRaises(IncompleteOutput): parse_section("ted", truncated)
        with self.assertRaises(IncompleteOutput): parse_section("ted", "")
    def test_partial_sections_rejected(self):
        with self.assertRaises(IncompleteOutput): parse_section("ospf", "garbage")
        with self.assertRaises(IncompleteOutput): parse_section("tunnels", "HNA-X 1.1.1.1 - - up")
        with self.assertRaises(IncompleteOutput): parse_section("device", "R1 uptime is 1 day")
    def test_atomic_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "snap.json")
            write_snapshot_atomic(p, {"a": 1}); write_snapshot_atomic(p, {"a": 2})
            self.assertEqual(json.load(open(p)), {"a": 2})
            self.assertEqual(os.listdir(d), ["snap.json"])  # no temp leftovers
    def test_start_to_start_and_overrun(self):
        devs = [{"id": "R1", "mgmt_ip": "172.31.250.1"}]
        raw = {"show version": "R1 uptime is 1 day\nVersion 15.4(2)T4",
               "show ip interface brief": "Ethernet0/0 10.0.0.1 YES manual up up",
               "show ip ospf neighbor": "Neighbor ID Pri State Dead Time Address Interface",
               "show mpls traffic-eng topology": TED_RAW,
               "show ip rsvp interface": "Interface RSVP allocated if_max flow_max",
               "show mpls traffic-eng tunnels brief": "Displayed 0 tunnels"}
        poller = Poller(devs, lambda d: (lambda cmd: raw[cmd]), interval=60)
        now = [1000.0]; starts = []
        orig = poller.run_cycle
        def fake_cycle():
            starts.append(now[0]); now[0] += 16; return {"duration_s": 16}
        poller.run_cycle = fake_cycle
        metrics = poller.run_scheduled(2.5, clock=lambda: now[0],
                                       sleep=lambda s: now.__setitem__(0, now[0] + s))
        self.assertEqual(starts, [1000.0, 1060.0, 1120.0])  # start-to-start 60s
        self.assertTrue(all(m["overrun_s"] == 0 for m in metrics))
        # overrun: cycle longer than interval -> reported, no burst
        now[0] = 2000.0; starts.clear()
        def slow_cycle():
            starts.append(now[0]); now[0] += 75; return {"duration_s": 75}
        poller.run_cycle = slow_cycle
        metrics = poller.run_scheduled(2.5, clock=lambda: now[0],
                                       sleep=lambda s: now.__setitem__(0, now[0] + s))
        self.assertEqual(metrics[0]["overrun_s"], 15)
        self.assertEqual(starts[1], 2075.0)
    def test_snapshot_health_degraded_on_incomplete(self):
        devs = [{"id": "R1", "mgmt_ip": "172.31.250.1"}]
        def bad(cmd):
            if "topology" in cmd: raise IncompleteOutput("truncated")
            return {"show version": "R1 uptime is 1 day\nVersion 15.4",
                    "show ip interface brief": "Ethernet0/0 10.0.0.1 YES manual up up",
                    "show ip ospf neighbor": "Neighbor ID Pri State",
                    "show ip rsvp interface": "Interface RSVP a b c",
                    "show mpls traffic-eng tunnels brief": "Displayed 0"}[cmd]
        poller = Poller(devs, lambda d: bad)
        poller.run_cycle(force=True)
        snap = poller.snapshot()
        self.assertFalse(snap["healthy"]); self.assertEqual(snap["health"], "degraded")
        self.assertEqual(snap["devices"][0]["sections"]["ted"]["status"], "incomplete")

if __name__ == "__main__":
    unittest.main()
