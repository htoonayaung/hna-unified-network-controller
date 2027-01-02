"""HNA-008A offline qualification tests (recorded fixtures only).
Run: PYTHONPATH=backend python3 -m unittest discover -s tests/hna008a -v"""
import copy, glob, json, os, sys, unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from hna.poll_runner import DESIGN_INTENTS
from hna.runtime_qualification import BLOCKED_POWER_OUTAGE, qualify_run
from hna.ted_parser import parse_ted

FIX = os.path.join(os.path.dirname(__file__), "..", "hna007c2", "fixtures")
NOW = datetime(2027, 1, 2, 1, 23, tzinfo=timezone.utc)


def sources(now):
    out = {}
    for f in sorted(glob.glob(os.path.join(FIX, "r*_ted.json"))):
        d = json.load(open(f))
        out[d["device"]] = parse_ted(d["ted"], observed_at=now.isoformat())
    return out


def registry(trust="console_verified", drop=None):
    return {"schema": "hna.trust/1", "devices": [
        {"id": f"R{i}", "mgmt_ip": f"172.31.250.{i}",
         "fingerprint": f"SHA256:fp{i}", "trust": trust}
        for i in range(1, 11) if f"R{i}" != drop]}


def cycle(minute=0, **over):
    now = NOW + timedelta(minutes=minute)
    c = {"observed_at": now, "sources": sources(now),
         "provenance": {"source": "fixture"},
         "tunnels": [{"name": n, "state": "up/up"} for n in DESIGN_INTENTS],
         "retention": {"cycles_stored": 3, "retention_limit": 1440,
                       "db_bytes": 1024}}
    c.update(over)
    return c


class Qualification(unittest.TestCase):
    def test_three_fixture_cycles_pass_but_live_blocked(self):
        r = qualify_run([cycle(i) for i in range(3)], registry(),
                        design_intents=DESIGN_INTENTS)
        self.assertTrue(r["fixture_pass"], r["cycles"][0]["findings"])
        self.assertEqual(r["verdict"], BLOCKED_POWER_OUTAGE)
        self.assertEqual(r["live_polling"], BLOCKED_POWER_OUTAGE)
        c0 = r["cycles"][0]
        self.assertEqual((c0["trusted_devices"], c0["ted"]["directed_link_count"],
                          c0["ted"]["physical_link_count"]), (10, 36, 18))

    def test_unverified_or_missing_trust_never_healthy(self):
        for reg in (registry("tofu_enrolled"), registry(drop="R7")):
            r = qualify_run([cycle(i) for i in range(3)], reg,
                            design_intents=DESIGN_INTENTS,
                            live_runtime_available=True)
            self.assertEqual(r["verdict"], "FAIL")
            self.assertFalse(any(c["healthy"] for c in r["cycles"]))

    def test_incomplete_inventory_and_tunnel_finding_fail(self):
        bad = cycle(0)
        del bad["sources"]["R3"]
        r = qualify_run([bad, cycle(1), cycle(2)], registry(),
                        design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "FAIL")  # streak broken, only 2 left
        r = qualify_run([cycle(i, tunnels=[{"name": n, "state": "up/up"} for n in DESIGN_INTENTS[:-1]])
                         for i in range(3)], registry(),
                        design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "FAIL")

    def test_retention_overflow_fails(self):
        r = qualify_run([cycle(i, retention={"cycles_stored": 2000,
                                             "retention_limit": 1440,
                                             "db_bytes": 1})
                         for i in range(3)], registry(),
                        design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "FAIL")

    def test_missing_retention_evidence_fails(self):
        live = {"provenance": {"source": "live"}}
        for over in ({"retention": None}, {"retention": {}},
                     {"retention": {"cycles_stored": 3}},
                     {"retention": {"cycles_stored": 3, "retention_limit": 0,
                                    "db_bytes": 1}}):
            r = qualify_run([cycle(i, **live, **over) for i in range(3)],
                            registry(), design_intents=DESIGN_INTENTS,
                            live_runtime_available=True)
            self.assertEqual(r["verdict"], "FAIL", over)
            self.assertFalse(any(c["healthy"] for c in r["cycles"]), over)
            self.assertTrue(any("retention" in f
                                for f in r["cycles"][0]["findings"]), over)
        cyc = cycle(0, **live); del cyc["retention"]
        r = qualify_run([cyc, cycle(1, **live), cycle(2, **live)], registry(),
                        design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "FAIL")

    def test_missing_design_intents_and_empty_tunnels_fail(self):
        live = {"provenance": {"source": "live"}}
        for kw in ({}, {"design_intents": None}, {"design_intents": []}):
            r = qualify_run([cycle(i, **live) for i in range(3)], registry(),
                            live_runtime_available=True, **kw)
            self.assertEqual(r["verdict"], "FAIL", kw)
            self.assertFalse(any(c["healthy"] for c in r["cycles"]), kw)
        r = qualify_run([cycle(i, tunnels=[], **live) for i in range(3)],
                        registry(), design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertFalse(any(c["healthy"] for c in r["cycles"]))

    def test_fixture_provenance_cannot_pass_live_gate(self):
        for prov in ({"source": "fixture"}, {"source": "synthetic"}, {}, None):
            r = qualify_run([cycle(i, provenance=prov) for i in range(3)],
                            registry(), design_intents=DESIGN_INTENTS,
                            live_runtime_available=True)
            self.assertEqual(r["verdict"], "FAIL", prov)
            self.assertFalse(any(c["healthy"] for c in r["cycles"]), prov)
        cyc = cycle(0); del cyc["provenance"]
        r = qualify_run([cyc, cycle(1), cycle(2)], registry(),
                        design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "FAIL")
        # Same cycles with source=live do pass the (offline-evaluated) live gate.
        r = qualify_run([cycle(i, provenance={"source": "live"})
                         for i in range(3)], registry(),
                        design_intents=DESIGN_INTENTS,
                        live_runtime_available=True)
        self.assertEqual(r["verdict"], "PASS", r["cycles"][0]["findings"])


if __name__ == "__main__":
    unittest.main()
