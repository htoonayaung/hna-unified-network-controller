"""HNA-008A live TED runtime qualification — OFFLINE evaluation only.

Evaluates recorded polling cycles (fixtures or, once power is restored,
sanitized live cycle records) against the qualification gate. This module
never contacts a device. Live polling/browser runtime status is reported
as BLOCKED_POWER_OUTAGE until the owner confirms VM availability; a
fixture pass is never presented as live qualification.
"""
from .trust_gate import require_console_verified, TrustGateError, validate_ted_sources

BLOCKED_POWER_OUTAGE = "BLOCKED_POWER_OUTAGE"
EXPECTED_DEVICES = [f"R{i}" for i in range(1, 11)]


def qualify_cycle(cycle, registry, *, expected_devices=EXPECTED_DEVICES,
                  expected_nodes=10, expected_directed=36,
                  expected_physical=18, design_intents=None):
    """One cycle: {observed_at(dt), sources{dev:ted}, tunnels[list],
    retention{cycles_stored, retention_limit, db_bytes}} -> report.
    Fail-closed: any missing/unverified/mismatched trust, incomplete
    source inventory, broken reverse pairing, tunnel finding, or
    retention overflow makes healthy=False."""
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
    if design_intents is not None:
        missing = sorted(set(design_intents) - set(tunnels))
        extra = sorted(set(tunnels) - set(design_intents))
        if missing or extra:
            findings.append(f"tunnel reconciliation missing={missing} extra={extra}")
    ret = cycle.get("retention") or {}
    if ret.get("cycles_stored", 0) > ret.get("retention_limit", 0):
        findings.append("retention overflow: stored cycles exceed limit")
    return {"healthy": not findings, "findings": findings,
            "trusted_devices": trusted, "ted": ted,
            "tunnel_count": len(tunnels), "retention": ret}


def qualify_run(cycles, registry, *, required_consecutive=3,
                live_runtime_available=False, **kw):
    """Qualification needs `required_consecutive` healthy cycles in a row.
    Without live runtime the verdict stays BLOCKED_POWER_OUTAGE even when
    recorded fixtures pass every check."""
    reports = [qualify_cycle(c, registry, **kw) for c in cycles]
    streak = best = 0
    for r in reports:
        streak = streak + 1 if r["healthy"] else 0
        best = max(best, streak)
    fixture_pass = best >= required_consecutive
    if not live_runtime_available:
        verdict = BLOCKED_POWER_OUTAGE
    else:
        verdict = "PASS" if fixture_pass else "FAIL"
    return {"verdict": verdict, "fixture_pass": fixture_pass,
            "best_consecutive_healthy": best,
            "required_consecutive": required_consecutive,
            "live_polling": verdict if not live_runtime_available else "RUN",
            "browser_runtime": verdict if not live_runtime_available else "RUN",
            "cycles": reports}
