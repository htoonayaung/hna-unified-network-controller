"""HNA-007C3 live-CSPF adapter — FIXTURE/OFFLINE ONLY, not activated.

Converts validated directional TED into the existing offline CSPF engine
contracts (hna.domain / hna.planner, HNA-004C). No duplicate engine.
Fail-closed: refuses unless (a) every source device is console_verified
in the trust registry and (b) TED consistency validation passes.
Live activation still requires a separate owner decision; nothing here
touches a router.
"""
import uuid
from datetime import datetime, timezone

from .domain import Link, Request, Snapshot
from .planner import compute
from .trust_gate import require_console_verified, require_cspf_ready, validate_ted_sources

_NS = uuid.UUID("6f1c2f4e-7a2b-4c3d-9e5f-0a1b2c3d4e5f")  # stable HNA namespace


def node_uuid(router_id):
    return uuid.uuid5(_NS, f"router:{router_id}")


def link_uuid(directed_link_id):
    return uuid.uuid5(_NS, f"directed:{directed_link_id}")


def physical_uuid(physical_link_id):
    return uuid.uuid5(_NS, f"physical:{physical_link_id}")


def ted_to_snapshot(sources, registry, *, now=None, stale_after_s=180,
                    expected_nodes=10, expected_directed=36):
    """sources: {device_id: parsed TED}. Returns (Snapshot, report).
    Raises TrustGateError / TedValidationError before building anything
    consumable when a gate is closed."""
    now = now or datetime.now(timezone.utc)
    require_console_verified(registry, sorted(sources))
    report = require_cspf_ready(validate_ted_sources(
        sources, now=now, stale_after_s=stale_after_s,
        expected_nodes=expected_nodes, expected_directed=expected_directed))
    # merged view: validation proved all sources agree; take first source
    ted = sources[sorted(sources)[0]]
    observed = ted["observed_at"]
    if isinstance(observed, str):
        observed = datetime.fromisoformat(observed.replace("Z", "+00:00"))
    links = tuple(Link(
        id=link_uuid(l["directed_link_id"]),
        physical_id=physical_uuid(l["physical_link_id"]),
        src=node_uuid(l["src_router_id"]), dst=node_uuid(l["dst_router_id"]),
        metric=l["te_metric"],
        reservable_bps=l["max_reservable_bw_global_kbps"] * 1000,
        unreserved_bps=tuple(l["unreserved_bw_global_bps"]),
        state="up", quality="verified", observed_at=observed,
    ) for l in ted["directed_links"])
    snap = Snapshot(
        id=uuid.uuid5(_NS, f"snapshot:{observed.isoformat()}"),
        environment=uuid.uuid5(_NS, "environment:pnetlab-r1-r10"),
        observed_at=observed,
        nodes=tuple(node_uuid(n) for n in report["nodes"]),
        links=links, complete=True,
        # domain contract only allows "synthetic" until the Lead extends it
        # for live provenance; this adapter is fixture/offline-only.
        provenance="synthetic")
    return snap, report


def plan_on_ted(sources, registry, *, src_router_id, dst_router_id,
                bandwidth_bps, backup_mode="link", now=None, **kw):
    """Offline what-if on recorded TED fixtures via the existing engine.
    Router IDs are IGP ids (e.g. '1.1.1.1'). Returns (Result, report,
    id_map) where id_map translates UUIDs back to router/link ids."""
    snap, report = ted_to_snapshot(sources, registry, now=now, **kw)
    req = Request(src=node_uuid(src_router_id), dst=node_uuid(dst_router_id),
                  bandwidth_bps=bandwidth_bps, backup_mode=backup_mode)
    # engine freshness window is 120s from snapshot time; fixture replay
    # evaluates at snapshot time unless caller pins `now` inside it
    eval_now = now or snap.observed_at
    result = compute(snap, req, eval_now)
    ted = sources[sorted(sources)[0]]
    id_map = {str(node_uuid(n)): n for n in report["nodes"]}
    id_map.update({str(link_uuid(l["directed_link_id"])): l["directed_link_id"]
                   for l in ted["directed_links"]})
    return result, report, id_map
