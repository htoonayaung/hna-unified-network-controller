"""HNA-009 live read-only state: polling snapshot -> UI/API state.

Modes are explicit and never conflated:
  LIVE        fresh (<stale_after) healthy live snapshot
  STALE       live snapshot older than stale_after (last-known shown)
  UNAVAILABLE no/invalid snapshot file
  SYNTHETIC   fixture only (mvp_fixture, separate endpoint)
CSPF preview reuses cspf_adapter -> domain/planner; activation disabled.
"""
import json, os
from datetime import datetime, timezone
from .mvp_fixture import POSITIONS

def _dt(v):
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None

def load_snapshot(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("provenance") == "live" else None
    except Exception:
        return None

def live_state(path, *, now=None, stale_after_s=180):
    return live_state_from_snapshot(load_snapshot(path), now=now, stale_after_s=stale_after_s)

def live_state_from_snapshot(snap, *, now=None, stale_after_s=180):
    now = now or datetime.now(timezone.utc)
    if snap is None or snap.get("provenance") != "live":
        return {"mode": "UNAVAILABLE", "operational": False,
                "cspf_activation": "disabled", "devices": [], "links": [],
                "tunnels": [], "snapshot": {"links": []}, "notes": ["No validated live snapshot available."]}
    collected = _dt(snap.get("collected_at"))
    age = (now - collected).total_seconds() if collected else None
    stale = age is None or age > stale_after_s or not snap.get("healthy")
    mode = "STALE" if stale else "LIVE"
    devices, tunnels, ted = [], [], None
    for d in snap.get("devices", []):
        n = int(d["id"][1:]) if str(d.get("id",""))[1:].isdigit() else 0
        sec = d.get("sections", {})
        dev = (sec.get("device") or {}).get("data") or {}
        devices.append({"id": d["id"], "name": d["id"], "role": "PE",
            "vendor": dev.get("os_version") or "Cisco IOS",
            "management_status": "POLLED" if sec else "UNAVAILABLE",
            "x": POSITIONS.get(n, (100, 100))[0], "y": POSITIONS.get(n, (100, 100))[1],
            "sections": {k: v.get("status") for k, v in sec.items()}})
        if ted is None and (sec.get("ted") or {}).get("status") == "ok":
            ted = (sec["ted"].get("data") or {})
        for t in ((sec.get("tunnels") or {}).get("data") or {}).get("tunnels", []):
            if t.get("down_if") and t["name"].startswith(f"HNA-TE-{d['id']}-TO-"):  # head-end only, not midpoint
                tunnels.append({"id": t["name"], "name": t["name"],
                    "headend": d["id"], "tailend": t.get("destination"),
                    "operational_state": t.get("state"), "configured_nodes": [],
                    "up": str(t.get("state","")).lower() in ("up", "up/up")})
    links = []
    for l in (ted or {}).get("directed_links", []):
        src = "R" + l["src_router_id"].split(".")[-1]
        dst = "R" + l["dst_router_id"].split(".")[-1]
        links.append({"id": l["directed_link_id"], "physical_id": l["physical_link_id"],
            "src": src, "dst": dst, "metric": l["te_metric"], "state": "up",
            "quality": "verified" if not stale else "stale",
            "unreserved_bps": l["unreserved_bw_global_bps"],
            "reservable_bps": l["max_reservable_bw_global_kbps"] * 1000})
    return {"mode": mode, "revision": snap.get("collected_at"), "snapshot": {"links": links}, "operational": mode == "LIVE",
            "cspf_activation": "disabled", "collected_at": snap.get("collected_at"),
            "age_s": round(age) if age is not None else None,
            "healthy": bool(snap.get("healthy")), "ted_summary": snap.get("ted_summary"),
            "devices": devices, "links": links, "tunnels": tunnels,
            "notes": [f"{mode}: live polling snapshot, read-only.",
                      "CSPF preview only; activation disabled pending owner approval."]}

def live_cspf_preview(path, registry, *, src, dst, bandwidth_bps, now=None):
    """Existing engine via cspf_adapter on normalized live TED.
    Refuses stale/unavailable; never activates/reserves anything."""
    return live_cspf_preview_from_snapshot(load_snapshot(path), registry, src=src,
                                           dst=dst, bandwidth_bps=bandwidth_bps, now=now)

def live_cspf_preview_from_snapshot(snap, registry, *, src, dst, bandwidth_bps, now=None):
    st = live_state_from_snapshot(snap, now=now)
    if st["mode"] != "LIVE":
        return {"mode": st["mode"], "status": "REFUSED_NOT_LIVE",
                "cspf_activation": "disabled", "result": None}
    sources = {d["id"]: d["sections"]["ted"]["data"] for d in snap["devices"]
               if (d["sections"].get("ted") or {}).get("status") == "ok"}
    from .cspf_adapter import plan_on_ted
    result, report, id_map = plan_on_ted(
        sources, registry, src_router_id=f"1.1.1.{src[1:]}",
        dst_router_id=f"1.1.1.{dst[1:]}", bandwidth_bps=bandwidth_bps,
        now=now)
    def conv(p):
        if not p: return None
        d = p.model_dump(mode="json") if hasattr(p, "model_dump") else dict(p)
        d["nodes"] = ["R" + id_map.get(str(n), str(n)).split(".")[-1]
                      for n in d.get("nodes", [])]
        return d
    r = result.model_dump(mode="json") if hasattr(result, "model_dump") else dict(result)
    r["primary"] = conv(result.primary); r["backup"] = conv(result.backup)
    return {"mode": "LIVE", "status": r.get("status"),
            "cspf_activation": "disabled", "result": r,
            "ted": {"nodes": report["node_count"],
                    "directed": report["directed_link_count"],
                    "physical": report["physical_link_count"]}}
