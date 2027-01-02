"""HNA-008A live TED runtime qualification — OFFLINE evaluation only.

Evaluates recorded polling cycles (fixtures or, once power is restored,
sanitized live cycle records) against the qualification gate. This module
never contacts a device. Live polling/browser runtime status is reported
as BLOCKED_POWER_OUTAGE until the owner confirms VM availability; a
fixture pass is never presented as live qualification.
"""
import hashlib, json
from datetime import datetime, timezone
from .trust_gate import require_console_verified, TrustGateError, validate_ted_sources

BLOCKED_POWER_OUTAGE = "BLOCKED_POWER_OUTAGE"
EXPECTED_DEVICES = [f"R{i}" for i in range(1, 11)]


def _provenance_source(cycle):
    prov = cycle.get("provenance")
    if isinstance(prov, dict):
        return prov.get("source")
    return cycle.get("source")


def qualify_cycle(cycle, registry, *, expected_devices=EXPECTED_DEVICES,
                  expected_nodes=10, expected_directed=36,
                  expected_physical=18, design_intents=None,
                  require_live_provenance=False, require_tunnel_up=False):
    """One cycle: {observed_at(dt), sources{dev:ted}, tunnels[list],
    retention{cycles_stored, retention_limit, db_bytes},
    provenance{source}} -> report.
    Fail-closed: any missing/unverified/mismatched trust, incomplete
    source inventory, broken reverse pairing, tunnel finding, missing
    design intents, missing/invalid retention evidence, retention
    overflow, or (for live qualification) non-live provenance makes
    healthy=False."""
    findings = []
    sources = cycle.get("sources") or {}
    if sorted(sources) != sorted(expected_devices):
        findings.append(
            f"source inventory {sorted(sources)} != expected {sorted(expected_devices)}")
    try:
        require_console_verified(registry, expected_devices)
        trusted = len(expected_devices)
    except TrustGateError as e:
        trusted = 0
        findings.append(str(e))
    ted = validate_ted_sources(
        sources, now=cycle.get("observed_at"),
        expected_nodes=expected_nodes, expected_directed=expected_directed)
    findings += ted["findings"]
    if ted["physical_link_count"] != expected_physical:
        findings.append(
            f"physical pairs {ted['physical_link_count']} != {expected_physical}")
    tunnels = cycle.get("tunnels") or []
    # existence != operational UP: dict entries carry state; bare names
    # prove existence only and fail when UP state is required (live).
    names, not_up = [], []
    for t in tunnels:
        if isinstance(t, dict):
            name = t.get("name") or t.get("id")
            state = str(t.get("state") or t.get("operational_state") or "").lower()
            if name: names.append(name)
            if state not in ("up", "up/up"):
                not_up.append(f"{name}:{state or 'unknown'}")
        else:
            names.append(t)
            not_up.append(f"{t}:existence-only")
    if require_tunnel_up and not_up:
        findings.append(f"tunnels not operational UP: {sorted(not_up)}")
    if len(names) != len(set(names)):
        findings.append("duplicate tunnel entries in cycle")
    if not design_intents:
        findings.append("design_intents required: missing or empty, "
                        "tunnel reconciliation cannot pass")
    else:
        missing = sorted(set(design_intents) - set(names))
        extra = sorted(set(names) - set(design_intents))
        if missing or extra:
            findings.append(f"tunnel reconciliation missing={missing} extra={extra}")
    if not tunnels:
        findings.append("tunnel inventory empty: reconciliation cannot pass")
    ret = cycle.get("retention")
    if not isinstance(ret, dict) or not ret:
        findings.append("retention evidence required: missing or empty")
        ret = ret if isinstance(ret, dict) else {}
    else:
        for key in ("cycles_stored", "retention_limit", "db_bytes"):
            val = ret.get(key)
            if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                findings.append(f"retention evidence invalid: {key}={val!r}")
        if isinstance(ret.get("retention_limit"), int) and ret["retention_limit"] <= 0:
            findings.append("retention evidence invalid: retention_limit must be > 0")
        if (isinstance(ret.get("cycles_stored"), int)
                and isinstance(ret.get("retention_limit"), int)
                and ret["cycles_stored"] > ret["retention_limit"]):
            findings.append("retention overflow: stored cycles exceed limit")
    if require_live_provenance and _provenance_source(cycle) != "live":
        findings.append(
            f"live provenance required: source={_provenance_source(cycle)!r} != 'live'")
    return {"healthy": not findings, "findings": findings,
            "trusted_devices": trusted, "ted": ted,
            "tunnel_count": len(names), "tunnels_not_up": sorted(not_up), "retention": ret}


def _cycle_fingerprint(cycle):
    """Replay identity: explicit cycle_id, else hash of observed_at +
    tunnel inventory + retention counters (sources excluded: identical
    TED across cycles is normal, identical timestamp is replay)."""
    if cycle.get("cycle_id"):
        return f"id:{cycle['cycle_id']}"
    payload = json.dumps({
        "observed_at": str(cycle.get("observed_at")),
        "tunnels": cycle.get("tunnels"),
        "retention": cycle.get("retention")}, sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(payload.encode()).hexdigest()


def _as_dt(v):
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if isinstance(v, str):
        try:
            d = datetime.fromisoformat(v.replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def qualify_run(cycles, registry, *, required_consecutive=3,
                live_runtime_available=False, now=None, max_age_s=180,
                max_gap_s=180, **kw):
    """Latest consecutive healthy cycles decide. Duplicate/replayed,
    out-of-order, stale or over-gap cycles break the streak and are
    never healthy. Live provenance/UP requirements cannot be
    overridden by callers when live runtime is claimed."""
    if live_runtime_available:
        kw["require_live_provenance"] = True   # no caller override
        kw["require_tunnel_up"] = True
    else:
        kw.setdefault("require_live_provenance", False)
    now = _as_dt(now) if now else None
    reports, seen, prev_at = [], set(), None
    for c in cycles:
        r = qualify_cycle(c, registry, **kw)
        at = _as_dt(c.get("observed_at"))
        fp = _cycle_fingerprint(c)
        if fp in seen:
            r["findings"].append("duplicate/replayed cycle rejected")
        seen.add(fp)
        if at is None:
            r["findings"].append("cycle observed_at missing/invalid")
        else:
            if prev_at is not None and at <= prev_at:
                r["findings"].append("cycle out of order / replayed timestamp")
            if prev_at is not None and (at - prev_at).total_seconds() > max_gap_s:
                r["findings"].append(
                    f"cycle gap {(at-prev_at).total_seconds():.0f}s > {max_gap_s}s: "
                    "not consecutive")
            if now is not None and (now - at).total_seconds() > max_age_s:
                r["findings"].append(
                    f"stale cycle: age {(now-at).total_seconds():.0f}s > {max_age_s}s")
            if now is not None and at > now:
                r["findings"].append("cycle observed_at in the future")
            prev_at = at
        r["healthy"] = not r["findings"]
        r["observed_at"] = at.isoformat() if at else None
        reports.append(r)
    streak = 0
    for r in reversed(reports):          # latest consecutive only
        if not r["healthy"]:
            break
        streak += 1
    passed = streak >= required_consecutive
    if not live_runtime_available:
        verdict = BLOCKED_POWER_OUTAGE
    else:
        verdict = "PASS" if passed else "FAIL"
    return {"verdict": verdict, "fixture_pass": passed,
            "best_consecutive_healthy": streak,
            "latest_consecutive_healthy": streak,
            "required_consecutive": required_consecutive,
            "live_polling": verdict if not live_runtime_available else "RUN",
            "browser_runtime": verdict if not live_runtime_available else "RUN",
            "cycles": reports}
