"""HNA-010 validated observation snapshot contract (Luna runtime -> Codex persistence).

The existing approved 60-second read-only poller produces a snapshot dict.
This module is the agreed ingest contract: it validates a snapshot and
normalizes it into persistence-ready observation records. It never writes
to a database, never touches routers, and never upgrades provenance:
only provenance == "live" snapshots can become LIVE observations.
Incomplete, unhealthy, false-provenance or stale snapshots are rejected
for LIVE ingest; stale-but-valid snapshots normalize with mode STALE so
the API/UI can show last-known state without claiming LIVE.
"""
from datetime import datetime, timezone

SCHEMA = "hna.observation_snapshot/1"
EXPECTED_DEVICES = 10
EXPECTED_DIRECTED = 36
EXPECTED_PHYSICAL = 18
EXPECTED_TUNNELS = 6


class ContractError(ValueError):
    pass


def _dt(v):
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def validate_snapshot(snap, *, now=None, stale_after_s=180):
    """Return normalized observation dict or raise ContractError.

    Mode is LIVE only when fresh + healthy + complete; STALE when valid
    but older than stale_after_s. Anything else is rejected, never
    silently downgraded to SYNTHETIC or upgraded to LIVE.
    """
    now = now or datetime.now(timezone.utc)
    if not isinstance(snap, dict):
        raise ContractError("snapshot not an object")
    if snap.get("provenance") != "live":
        raise ContractError("provenance must be live")
    collected = _dt(snap.get("collected_at"))
    if collected is None:
        raise ContractError("collected_at missing/invalid")
    if not snap.get("healthy"):
        raise ContractError("snapshot not healthy")
    devices = snap.get("devices") or []
    if len(devices) != EXPECTED_DEVICES:
        raise ContractError(f"devices {len(devices)} != {EXPECTED_DEVICES}")
    ted = snap.get("ted_summary") or {}
    if ted.get("directed_link_count") != EXPECTED_DIRECTED or \
            ted.get("physical_link_count") != EXPECTED_PHYSICAL:
        raise ContractError("TED incomplete: directed/physical mismatch")
    tunnels = []
    for d in devices:
        sec = d.get("sections") or {}
        if not sec:
            raise ContractError(f"device {d.get('id')} has no sections")
        for t in ((sec.get("tunnels") or {}).get("data") or {}).get("tunnels", []):
            if t.get("down_if") and str(t.get("name", "")).startswith(
                    f"HNA-TE-{d['id']}-TO-"):
                tunnels.append({"name": t["name"], "headend": d["id"],
                                "destination": t.get("destination"),
                                "state": t.get("state"),
                                "up": str(t.get("state", "")).lower()
                                in ("up", "up/up")})
    if len(tunnels) != EXPECTED_TUNNELS:
        raise ContractError(f"tunnels {len(tunnels)} != {EXPECTED_TUNNELS}")
    if not all(t["up"] for t in tunnels):
        raise ContractError("tunnel not operationally UP")
    age = (now - collected).total_seconds()
    if age < -60:
        raise ContractError("collected_at in future (replay/clock skew)")
    mode = "STALE" if age > stale_after_s else "LIVE"
    return {
        "schema": SCHEMA,
        "mode": mode,
        "provenance": "live",
        "collected_at": snap["collected_at"],
        "age_s": round(age),
        "healthy": True,
        "devices": [{"id": d["id"],
                     "sections": {k: v.get("status")
                                  for k, v in (d.get("sections") or {}).items()}}
                    for d in devices],
        "ted": {"nodes": ted.get("node_count"),
                "directed": EXPECTED_DIRECTED,
                "physical": EXPECTED_PHYSICAL,
                "source_device": ted.get("source_device")},
        "tunnels": sorted(tunnels, key=lambda t: t["name"]),
        "cspf_activation": "disabled",
    }
