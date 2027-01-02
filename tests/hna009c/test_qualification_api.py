import json
from pathlib import Path

from fastapi.testclient import TestClient
from hna.mvp import build_mvp

TOKEN = "fixture-token-1234567890_abcdefghijk"
AUTH = {"Authorization": "Bearer " + TOKEN}
URL = "/api/v1/qualification/observations"
EVIDENCE = Path(__file__).resolve().parents[2] / "contracts/live_evidence_2027-01-02.json"


def evidence_client(path=None):
    return TestClient(build_mvp(token=TOKEN, qualification_path=path))


def test_auth_and_read_only():
    client = evidence_client(EVIDENCE)
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post(URL, headers=AUTH).status_code == 405
    assert TestClient(build_mvp()).get(URL, headers=AUTH).status_code == 503


def test_recorded_qualification():
    response = evidence_client(EVIDENCE).get(URL, headers=AUTH)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["state"] == "STALE"
    assert data["operational"] is False
    assert data["observation"]["node_count"] == 10
    assert data["observation"]["directed_link_count"] == 36
    assert data["observation"]["physical_link_count"] == 18
    assert data["observation"]["tunnel_count"] == 6
    assert "environment" not in response.text
    assert "trust_checks_match" not in response.text


def test_missing_and_malformed(tmp_path):
    path = tmp_path / "evidence.json"
    client = evidence_client(path)
    for value in (None, "{", "{}", '{"schema":"invalid"}'):
        if value is not None:
            path.write_text(value, encoding="utf-8")
        assert client.get(URL, headers=AUTH).json() == {
            "state": "UNAVAILABLE", "operational": False, "observation": None}
    assert evidence_client().get(URL, headers=AUTH).json()["state"] == "UNAVAILABLE"


def test_fixture_provenance(tmp_path):
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    evidence["provenance"] = "fixture"
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(evidence), encoding="utf-8")
    assert evidence_client(path).get(URL, headers=AUTH).json()["state"] == "SYNTHETIC"
