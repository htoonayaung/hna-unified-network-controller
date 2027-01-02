"""HNA-007C3 trust gate / TED validation / retention / CSPF adapter tests.
Offline, recorded fixtures only. Run from repo root:
  PYTHONPATH=backend python3 -m unittest discover -s tests/hna007c3 -v
(CSPF adapter test needs pydantic+networkx, the pinned engine deps.)"""
import copy, glob, json, os, sqlite3, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from hna.polling import Poller
from hna.ted_parser import parse_ted
from hna.trust_gate import (TrustGateError, require_console_verified,
                            validate_ted_sources, verify_known_hosts)

FIX = os.path.join(os.path.dirname(__file__), "..", "hna007c2", "fixtures")
NOW = datetime(2027, 1, 2, 1, 23, tzinfo=timezone.utc)


def load_sources(now=NOW):
    out = {}
    for f in sorted(glob.glob(os.path.join(FIX, "r*_ted.json"))):
        d = json.load(open(f))
        out[d["device"]] = parse_ted(d["ted"], observed_at=now.isoformat())
    return out


def registry(trust="console_verified"):
    return {"schema": "hna.trust/1", "devices": [
        {"id": f"R{i}", "mgmt_ip": f"172.31.250.{i}",
         "fingerprint": f"SHA256:fp{i}", "trust": trust} for i in range(1, 11)]}


class TedGate(unittest.TestCase):
    def test_recorded_ted_consistent_36_18(self):
        r = validate_ted_sources(load_sources(), now=NOW,
                                 expected_nodes=10, expected_directed=36)
        self.assertTrue(r["cspf_ready"], r["findings"])
        self.assertEqual((r["node_count"], r["directed_link_count"],
                          r["physical_link_count"]), (10, 36, 18))

    def test_conflicting_bandwidth_rejected(self):
        s = load_sources()
        s["R3"]["directed_links"][0]["unreserved_bw_global_kbps"][7] += 1
        s["R3"]["directed_links"][0]["unreserved_bw_global_bps"][7] += 1000
        r = validate_ted_sources(s, now=NOW)
        self.assertFalse(r["cspf_ready"])
        self.assertTrue(any("conflicting" in f for f in r["findings"]))

    def test_duplicate_and_missing_reverse_rejected(self):
        s = load_sources()
        s["R1"]["directed_links"].append(dict(s["R1"]["directed_links"][0]))
        r = validate_ted_sources(s, now=NOW)
        self.assertFalse(r["cspf_ready"])
        s = load_sources()
        for dev in s:
            s[dev]["directed_links"] = [
                l for l in s[dev]["directed_links"]
                if not l["directed_link_id"].startswith("1.1.1.6->1.1.1.1:")]
        r = validate_ted_sources(s, now=NOW)
        self.assertFalse(r["cspf_ready"])
        self.assertTrue(any("missing reverse" in f or "pairing" in f
                            for f in r["findings"]))

    def test_stale_and_incomplete_priority_rejected(self):
        s = load_sources(now=NOW - timedelta(seconds=600))
        self.assertFalse(validate_ted_sources(s, now=NOW)["cspf_ready"])
        s = load_sources()
        s["R2"]["directed_links"][0]["unreserved_bw_global_kbps"][3] = None
        self.assertFalse(validate_ted_sources(s, now=NOW)["cspf_ready"])


class TrustGate(unittest.TestCase):
    def test_tofu_never_passes(self):
        with self.assertRaises(TrustGateError):
            require_console_verified(registry("tofu_enrolled"),
                                     [f"R{i}" for i in range(1, 11)])
        require_console_verified(registry(), [f"R{i}" for i in range(1, 11)])

    def test_known_hosts_match_and_mismatch(self):
        import base64
        blob = base64.b64encode(b"\x00\x00\x00\x07ssh-rsa" + b"x" * 32).decode()
        from hna.trust_gate import fingerprint_of_blob
        reg = registry()
        reg["devices"][0]["fingerprint"] = fingerprint_of_blob(blob)
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            fh.write(f"172.31.250.1 ssh-rsa {blob}\n")
            path = fh.name
        out = verify_known_hosts(path, reg)
        self.assertTrue(out["172.31.250.1"]["match"])
        self.assertFalse(out["172.31.250.2"]["match"])  # missing = fail-closed


def fake_transport(dev):
    def t(cmd):
        return {"show version": f"{dev['id']} uptime is 1 day\nVersion 15.4(2)T4",
                }.get(cmd, "")
    return t


class Retention(unittest.TestCase):
    def test_bounded_retention_and_no_truncation(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "p.db")
            p = Poller([{"id": "R1", "mgmt_ip": "172.31.250.1"}],
                       lambda d: (lambda cmd: (_ for _ in ()).throw(
                           Exception("unused"))),
                       db_path=db, retention_cycles=3)
            # drive storage directly through run_cycle with stub sections
            p.transport_factory = lambda d: fake_transport(d)
            for _ in range(6):
                p.run_cycle(force=True)
            con = sqlite3.connect(db)
            self.assertLessEqual(
                con.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 3)
            self.assertLessEqual(
                con.execute("SELECT COUNT(*) FROM cycles").fetchone()[0], 3)
            row = con.execute(
                "SELECT payload, payload_bytes FROM observations LIMIT 1").fetchone()
            self.assertEqual(len(row[0].encode()), row[1])  # stored whole

    def test_oversize_payload_rejected_not_truncated(self):
        with tempfile.TemporaryDirectory() as td:
            p = Poller([{"id": "R1", "mgmt_ip": "172.31.250.1"}],
                       lambda d: fake_transport(d),
                       db_path=os.path.join(td, "p.db"), max_payload_bytes=10)
            with self.assertRaises(ValueError):
                p.run_cycle(force=True)


class CspfAdapter(unittest.TestCase):
    def test_fixture_plan_and_gates(self):
        try:
            from hna.cspf_adapter import plan_on_ted
        except ImportError as e:  # engine deps absent: explicit, not silent
            self.skipTest(f"engine deps unavailable: {e}")
        sources = load_sources()
        result, report, id_map = plan_on_ted(
            sources, registry(), src_router_id="1.1.1.1",
            dst_router_id="1.1.1.10", bandwidth_bps=20_000_000, now=NOW)
        self.assertEqual(result.status, "FEASIBLE")
        self.assertIsNotNone(result.primary)
        self.assertEqual([id_map[str(n)] for n in result.primary.nodes][0], "1.1.1.1")
        self.assertEqual([id_map[str(n)] for n in result.primary.nodes][-1], "1.1.1.10")
        if result.backup:
            self.assertFalse(set(result.primary.edge_ids) & set(result.backup.edge_ids))
        with self.assertRaises(TrustGateError):  # TOFU cannot feed CSPF
            plan_on_ted(sources, registry("tofu_enrolled"),
                        src_router_id="1.1.1.1", dst_router_id="1.1.1.10",
                        bandwidth_bps=20_000_000, now=NOW)
        bad = copy.deepcopy(sources)
        bad["R5"]["directed_links"][0]["te_metric"] += 1
        with self.assertRaises(Exception):  # conflicting TED cannot feed CSPF
            plan_on_ted(bad, registry(), src_router_id="1.1.1.1",
                        dst_router_id="1.1.1.10",
                        bandwidth_bps=20_000_000, now=NOW)


if __name__ == "__main__":
    unittest.main()
