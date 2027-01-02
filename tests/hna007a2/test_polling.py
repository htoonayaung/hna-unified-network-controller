import os, sys, threading, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from hna.polling import Poller, SshUnavailable, IncompleteOutput, parse_section, reconcile_tunnels, is_allowed

def _ted_link(nbr, local, remote):
    bw = "\n".join(f"\tbw[{i}]: 0 100000 0" for i in range(8))
    return (f"      link[0]: Point-to-Point, Nbr IGP Id: {nbr}, nbr_node_id:2, gen:1\n"
            f"\t  frag_id 1, Intf Address:{local}, Nbr Intf Address:{remote}\n"
            f"\t  TE metric:10, IGP metric:10, attribute flags:0x0\n"
            f"\t  physical_bw: 100000 (kbps), max_reservable_bw_global: 100000 (kbps)\n{bw}\n")
# Valid directional TED contract: reciprocal resolved links, complete bw[0..7].
VALID_TED = ("My_System_id: 1.1.1.1 (ospf 1  area 0)\n"
             "IGP Id: 1.1.1.1, MPLS TE Id:1.1.1.1 Router Node  (ospf 1  area 0)\n"
             + _ted_link("1.1.1.2", "10.10.10.1", "10.10.10.2")
             + "IGP Id: 1.1.1.2, MPLS TE Id:1.1.1.2 Router Node  (ospf 1  area 0)\n"
             + _ted_link("1.1.1.1", "10.10.10.2", "10.10.10.1"))

RAW = {
 "show version": "Cisco IOS Software, Version 15.4(2)T4\nR1 uptime is 1 day",
 "show ip interface brief": "Interface IP-Address OK? Method Status Protocol\nEthernet0/0 10.10.10.1 YES manual up up",
 "show ip ospf neighbor": "Neighbor ID Pri State Dead Time Address Interface\n1.1.1.2 0 FULL/ - 00:00:39 10.10.10.2 Ethernet0/0",
 "show mpls traffic-eng topology": VALID_TED,
 "show ip rsvp interface": "Interface RSVP Allocated Max Flow\nEt0/0 ena 40M 100M 100M",
 "show mpls traffic-eng tunnels brief": "HNA-TE-R1-TO-R4 1.1.1.4 - Et0/0 up/up\nDisplayed 1 heads, 0 midpoints, 0 tails",
}
DEVICES = [{"id": f"R{i}", "mgmt_ip": f"172.31.250.{i}"} for i in range(1, 4)]

def ok_factory(dev):
    return lambda cmd: RAW[cmd]

class TestPolling(unittest.TestCase):
    def test_allowlist(self):
        self.assertTrue(is_allowed("show version"))
        self.assertFalse(is_allowed("configure terminal"))
        self.assertFalse(is_allowed("show run | include x"))
    def test_cycle_ok_and_freshness(self):
        p = Poller(DEVICES, ok_factory, interval=60, stale_after=180)
        m = p.run_cycle(force=True)
        self.assertEqual((m["ok"], m["failed"]), (3, 0))
        self.assertFalse(p.freshness()["R1"]["device"]["stale"])
        self.assertTrue(p.freshness(at=time.time()+200)["R1"]["device"]["stale"])
    def test_ssh_unavailable_vs_parse_vs_unsupported(self):
        def bad(dev):
            def t(cmd):
                if dev["id"] == "R1": raise SshUnavailable("down")
                if cmd == "show version": return "% Invalid input detected"
                if cmd == "show ip interface brief": return "garbage"
                return RAW[cmd]
            return t
        p = Poller(DEVICES, bad)
        p.run_cycle(force=True)
        self.assertEqual(p.state["R1"]["device"]["status"], "ssh_unavailable")
        self.assertEqual(p.state["R2"]["device"]["status"], "unsupported")
        self.assertEqual(p.state["R2"]["interfaces"]["status"], "parse_error")
    def test_last_known_preserved_stale_and_backoff(self):
        state = {"fail": False}
        def factory(dev):
            def t(cmd):
                if state["fail"]: raise SshUnavailable("down")
                return RAW[cmd]
            return t
        p = Poller(DEVICES, factory, backoff_base=60)
        p.run_cycle(force=True); state["fail"] = True; p.run_cycle(force=True)
        sec = p.state["R1"]["device"]
        self.assertTrue(sec["stale"]); self.assertIsNotNone(sec["data"])
        self.assertEqual(sec["last_status"], "ssh_unavailable")
        self.assertGreater(p.next_due["R1"], time.time())
        m = p.run_cycle()  # backoff: all skipped
        self.assertEqual(len(m["skipped_backoff"]), 3)
    def test_no_overlap(self):
        started = threading.Event()
        def slow(dev):
            def t(cmd):
                started.set(); time.sleep(0.5); return RAW[cmd]
            return t
        p = Poller(DEVICES[:1], slow)
        th = threading.Thread(target=lambda: p.run_cycle(force=True)); th.start()
        started.wait(2)
        self.assertIsNone(p.run_cycle(force=True))
        th.join()
    def test_reconcile(self):
        snap = [{"sections": {"tunnels": {"data": {"tunnels": [
            {"name": "HNA-TE-R1-TO-R4", "down_if": "Et0/0"},
            {"name": "HNA-TE-R10-TO-R8", "down_if": "Et0/1"}]}}}}]
        r = reconcile_tunnels(snap, ["HNA-TE-R1-TO-R4"])
        self.assertEqual(r["extra"], ["HNA-TE-R10-TO-R8"]); self.assertEqual(r["missing"], [])
    def test_ted_positive_directional_contract(self):
        ted = parse_section("ted", VALID_TED)
        self.assertEqual((ted["node_count"], ted["directed_link_count"], ted["physical_link_count"]), (2, 2, 1))
    def test_ted_legacy_fixture_rejected(self):
        # Pre-directional invented format is invalid, must never be healthy.
        with self.assertRaises(IncompleteOutput):
            parse_section("ted", "Node 1: 1.1.1.1\n10.10.10.1 -> 10.10.10.2")
    def test_ted_truncated_bw_rejected(self):
        with self.assertRaises(IncompleteOutput):
            parse_section("ted", VALID_TED.replace("\tbw[7]: 0 100000 0\n", "", 1))
    def test_ted_unresolved_reverse_rejected(self):
        one_way = VALID_TED.split("IGP Id: 1.1.1.2")[0]
        with self.assertRaises(IncompleteOutput):
            parse_section("ted", one_way)
    def test_empty_ospf_is_ok(self):
        self.assertEqual(parse_section("ospf", "Neighbor ID Pri State"), [])
if __name__ == "__main__":
    unittest.main()
