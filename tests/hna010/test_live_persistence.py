import copy, sys, unittest, os
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
sys.path.insert(0, str(Path(__file__).parent))
from test_observation_contract import snap, NOW
import sqlalchemy as sa
from hna.persistence.live_observations import LiveObservationStore
from hna.observation_contract import ContractError

TOKEN = "t" * 40

def store():
    url = os.environ.get("HNA_TEST_POSTGRES_URL")
    if url:
        from hna.persistence.live_observations import live_observation
        s = LiveObservationStore.from_url(url)
        with s.engine.begin() as conn:
            conn.execute(sa.delete(live_observation))
    else:
        s = LiveObservationStore(sa.create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=sa.StaticPool))
        s.create_all()
    return s

class TestPersistence(unittest.TestCase):
    def test_ingest_latest_live_then_stale_then_recovery(self):
        s = store()
        self.assertEqual(s.latest_state(now=NOW)["mode"], "UNAVAILABLE")
        inserted, norm = s.ingest(snap(30), now=NOW)
        self.assertTrue(inserted); self.assertEqual(norm["mode"], "LIVE")
        st = s.latest_state(now=NOW)
        self.assertEqual(st["mode"], "LIVE"); self.assertEqual(len(st["devices"]), 10)
        self.assertEqual(len(st["tunnels"]), 6)
        self.assertTrue(all(t["up"] for t in st["tunnels"]))
        # interruption: same persisted row ages -> STALE, never LIVE
        self.assertEqual(s.latest_state(now=NOW + timedelta(seconds=600))["mode"], "STALE")
        # recovery: newer snapshot -> LIVE again
        s2 = snap(10); s2["collected_at"] = (NOW + timedelta(seconds=590)).isoformat()
        for device in s2["devices"]:
            device["sections"]["ted"]["data"]["observed_at"] = s2["collected_at"]
        s.ingest(s2, now=NOW + timedelta(seconds=600))
        self.assertEqual(s.latest_state(now=NOW + timedelta(seconds=600))["mode"], "LIVE")

    def test_dedupe_replay(self):
        s = store(); s.ingest(snap(30), now=NOW)
        inserted, _ = s.ingest(snap(30), now=NOW)
        self.assertFalse(inserted); self.assertEqual(s.count(), 1)

    def test_rejects_synthetic_and_incomplete(self):
        s = store()
        bad = snap(30); bad["provenance"] = "synthetic"
        with self.assertRaises(ContractError): s.ingest(bad, now=NOW)
        bad2 = snap(30); bad2["devices"] = bad2["devices"][:5]
        with self.assertRaises(ContractError): s.ingest(bad2, now=NOW)
        broken = snap(30); del broken["devices"][0]["sections"]["ted"]
        with self.assertRaises(ContractError): s.ingest(broken, now=NOW)
        self.assertEqual(s.count(), 0)

    def test_api_auth_and_views(self):
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            self.skipTest("fastapi not installed")
        from hna.mvp import build_mvp
        s = store(); s.ingest(snap(30), now=datetime.now(timezone.utc))
        # collected_at is fixture NOW; age may be stale but mode must be explicit
        c = TestClient(build_mvp(token=TOKEN, observation_store=s))
        self.assertEqual(c.get("/api/v1/observations/latest").status_code, 401)
        h = {"Authorization": f"Bearer {TOKEN}"}
        r = c.get("/api/v1/observations/latest", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertIn(r.json()["mode"], ("LIVE", "STALE"))
        self.assertEqual(r.json()["source"], "persisted_observation")
        self.assertEqual(len(c.get("/api/v1/observations/topology", headers=h).json()["devices"]), 10)
        self.assertEqual(len(c.get("/api/v1/observations/tunnels", headers=h).json()["tunnels"]), 6)
        self.assertEqual(len(c.get("/api/v1/observations/links", headers=h).json()["links"]), 36)
        self.assertEqual(c.get("/api/v1/live/state", headers=h).json()["source"],
                         "persisted_observation")

    def test_api_unavailable_empty(self):
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            self.skipTest("fastapi not installed")
        from hna.mvp import build_mvp
        c = TestClient(build_mvp(token=TOKEN, observation_store=store()))
        h = {"Authorization": f"Bearer {TOKEN}"}
        self.assertEqual(c.get("/api/v1/observations/latest", headers=h).json()["mode"],
                         "UNAVAILABLE")

if __name__ == "__main__":
    unittest.main()
