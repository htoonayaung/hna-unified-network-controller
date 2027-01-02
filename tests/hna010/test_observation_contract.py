import copy, sys, unittest, json
from hna.ted_parser import parse_ted
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from hna.observation_contract import validate_snapshot, ContractError

NOW = datetime(2027, 1, 2, 8, 0, tzinfo=timezone.utc)

def snap(age_s=30):
    devices = []
    for i in range(1, 11):
        tunnels = []
        if i in (1, 4, 8, 10):
            tunnels = [{"name": f"HNA-TE-R{i}-TO-R{(i % 10) + 1}",
                        "down_if": "Tunnel1", "destination": "1.1.1.10",
                        "state": "up/up"}]
            if i in (1, 10):
                tunnels.append({"name": f"HNA-TE-R{i}-TO-R4",
                                "down_if": "Tunnel2",
                                "destination": "1.1.1.4", "state": "up/up"})
        fixture = Path(__file__).parents[1] / "hna007c2" / "fixtures" / f"r{i}_ted.json"
        ted = parse_ted(json.loads(fixture.read_text())["ted"], observed_at=(NOW - timedelta(seconds=age_s)).isoformat())
        devices.append({"id": f"R{i}", "sections": {
            "ted": {"status": "ok", "data": ted},
            "device": {"status": "ok"},
            "tunnels": {"status": "ok", "data": {"tunnels": tunnels}}}})
    return {"provenance": "live", "healthy": True,
            "collected_at": (NOW - timedelta(seconds=age_s)).isoformat(),
            "ted_summary": {"node_count": 10, "directed_link_count": 36,
                            "physical_link_count": 18, "source_device": "R1"},
            "devices": devices}

class TestContract(unittest.TestCase):
    def test_live(self):
        r = validate_snapshot(snap(), now=NOW)
        self.assertEqual(r["mode"], "LIVE")
        self.assertEqual(len(r["tunnels"]), 6)
        self.assertEqual(r["cspf_activation"], "disabled")
    def test_stale_not_live(self):
        self.assertEqual(validate_snapshot(snap(600), now=NOW)["mode"], "STALE")
    def test_false_provenance_rejected(self):
        s = snap(); s["provenance"] = "synthetic"
        with self.assertRaises(ContractError): validate_snapshot(s, now=NOW)
    def test_incomplete_devices_rejected(self):
        s = snap(); s["devices"] = s["devices"][:9]
        with self.assertRaises(ContractError): validate_snapshot(s, now=NOW)
    def test_incomplete_ted_rejected(self):
        s = snap(); s["ted_summary"]["directed_link_count"] = 35
        with self.assertRaises(ContractError): validate_snapshot(s, now=NOW)
    def test_down_tunnel_rejected(self):
        s = snap()
        s["devices"][0]["sections"]["tunnels"]["data"]["tunnels"][0]["state"] = "down"
        with self.assertRaises(ContractError): validate_snapshot(s, now=NOW)
    def test_unhealthy_rejected(self):
        s = snap(); s["healthy"] = False
        with self.assertRaises(ContractError): validate_snapshot(s, now=NOW)
    def test_future_replay_rejected(self):
        with self.assertRaises(ContractError):
            validate_snapshot(snap(-3600), now=NOW)

if __name__ == "__main__":
    unittest.main()
