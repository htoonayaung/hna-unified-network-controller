"""HNA-007C3 trust gate + TED consistency validation (fail-closed).

Trust states are explicit and never upgraded implicitly:
  tofu_enrolled      key pinned on first use; NOT independently verified
  console_verified   fingerprint read from the trusted PNETLab console
                     (`show crypto key mypubkey rsa`) and matched
  mismatch / unknown anything else
Operational consumption (CSPF, healthy snapshot) requires console_verified
for every device. TOFU alone never passes.
"""
import base64, hashlib, json
from datetime import datetime, timezone

TRUST_TOFU = "tofu_enrolled"
TRUST_VERIFIED = "console_verified"


class TrustGateError(Exception):
    pass


class TedValidationError(Exception):
    pass


def fingerprint_of_blob(b64_blob):
    raw = base64.b64decode(b64_blob)
    return "SHA256:" + base64.b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")


def load_registry(path):
    with open(path) as fh:
        reg = json.load(fh)
    if reg.get("schema") != "hna.trust/1":
        raise TrustGateError("unknown trust registry schema")
    return reg


def registry_by_ip(reg):
    return {d["mgmt_ip"]: d for d in reg.get("devices", [])}


def verify_known_hosts(known_hosts_path, reg):
    """Compare pinned known_hosts fingerprints against the registry.
    Returns {mgmt_ip: {pinned, registry, trust, match}}; fail-closed on
    missing entries."""
    pinned = {}
    try:
        lines = open(known_hosts_path).read().splitlines()
    except OSError as e:
        raise TrustGateError(f"known_hosts unreadable: {e}") from e
    for line in lines:
        parts = line.split()
        if len(parts) >= 3 and not line.startswith("#"):
            for host in parts[0].split(","):
                pinned[host] = fingerprint_of_blob(parts[2])
    out = {}
    for ip, dev in registry_by_ip(reg).items():
        out[ip] = {"device": dev["id"], "pinned_fingerprint": pinned.get(ip),
                   "registry_fingerprint": dev.get("fingerprint"),
                   "trust": dev.get("trust"),
                   "match": pinned.get(ip) is not None
                            and pinned.get(ip) == dev.get("fingerprint")}
    return out


def trust_status(reg, device_ids=None):
    """Per-device trust summary. verified only when console_verified."""
    out = {}
    for d in reg.get("devices", []):
        if device_ids is not None and d["id"] not in device_ids:
            continue
        out[d["id"]] = {"mgmt_ip": d["mgmt_ip"], "trust": d.get("trust"),
                        "verified": d.get("trust") == TRUST_VERIFIED,
                        "verified_at": d.get("verified_at"),
                        "method": d.get("method")}
    return out


def require_console_verified(reg, device_ids):
    """Fail-closed: raise unless every device is console_verified."""
    status = trust_status(reg, set(device_ids))
    missing = [d for d in device_ids if d not in status]
    unverified = [d for d, s in status.items() if not s["verified"]]
    if missing or unverified:
        raise TrustGateError(
            f"trust gate closed: missing={missing} not_console_verified={unverified}")
    return status


# ---------------- TED consistency validation ----------------
_BW_FIELDS = ("te_metric", "igp_metric", "physical_bw_kbps",
              "max_reservable_bw_global_kbps", "max_reservable_bw_sub_kbps")


def _parse_ts(v):
    if isinstance(v, datetime):
        return v
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))


def validate_ted_sources(sources, *, now=None, stale_after_s=180,
                         expected_nodes=None, expected_directed=None):
    """sources: {device_id: parsed TED dict from ted_parser.parse_ted}.
    Cross-checks every source against the others. Returns a report dict;
    report['cspf_ready'] is True only with zero findings. Never repairs,
    infers, or averages conflicting data."""
    now = now or datetime.now(timezone.utc)
    findings = []
    if not sources:
        return {"cspf_ready": False, "findings": ["no TED sources"],
                "directed_link_count": 0, "physical_link_count": 0, "nodes": []}
    by_id = {}          # directed_link_id -> {device: link}
    nodes = set()
    for dev, ted in sorted(sources.items()):
        if ted.get("stale"):
            findings.append(f"{dev}: TED marked stale")
        obs = ted.get("observed_at")
        if not obs:
            findings.append(f"{dev}: missing observed_at")
        else:
            try:
                age = (now - _parse_ts(obs)).total_seconds()
                if age < 0 or age > stale_after_s:
                    findings.append(f"{dev}: TED age {age:.0f}s outside 0..{stale_after_s}s")
            except Exception:
                findings.append(f"{dev}: unparseable observed_at {obs!r}")
        seen = set()
        for link in ted.get("directed_links", []):
            lid = link.get("directed_link_id")
            if not lid or link.get("resolution_status") != "resolved":
                findings.append(f"{dev}: unresolved/missing-reverse link "
                                f"{link.get('src_router_id')}->{link.get('dst_router_id')} "
                                f"status={link.get('resolution_status')}")
                continue
            if lid in seen:
                findings.append(f"{dev}: duplicate directed link {lid}")
            seen.add(lid)
            by_id.setdefault(lid, {})[dev] = link
            nodes.add(link["src_router_id"]); nodes.add(link["dst_router_id"])
            if not link.get("physical_link_id"):
                findings.append(f"{dev}: {lid} missing physical_link_id")
            for f in _BW_FIELDS:
                if link.get(f) is None:
                    findings.append(f"{dev}: {lid} missing {f}")
            for pool in ("unreserved_bw_global_kbps", "allocated_bw_kbps",
                         "unreserved_bw_sub_kbps"):
                vals = link.get(pool) or []
                if len(vals) != 8 or any(v is None for v in vals):
                    findings.append(f"{dev}: {lid} incomplete {pool} priorities 0-7")
            bps = link.get("unreserved_bw_global_bps") or []
            kbps = link.get("unreserved_bw_global_kbps") or []
            if len(bps) == 8 and len(kbps) == 8 and any(
                    b != (k * 1000 if k is not None else None)
                    for b, k in zip(bps, kbps)):
                findings.append(f"{dev}: {lid} kbps/bps unit mismatch")
    # cross-source consistency: same directed link must agree everywhere
    ref_devices = set(sources)
    for lid, per_dev in sorted(by_id.items()):
        if set(per_dev) != ref_devices:
            findings.append(f"{lid}: present in {sorted(per_dev)}, "
                            f"missing from {sorted(ref_devices - set(per_dev))}")
        sigs = {}
        for dev, link in per_dev.items():
            sig = tuple(link.get(f) for f in _BW_FIELDS) + (
                tuple(link.get("unreserved_bw_global_kbps") or []),
                tuple(link.get("allocated_bw_kbps") or []),
                link.get("physical_link_id"))
            sigs.setdefault(sig, []).append(dev)
        if len(sigs) > 1:
            findings.append(f"{lid}: conflicting bandwidth/metric/identity "
                            f"across sources {sorted(sigs.values())}")
        # reverse link must exist in the merged view
        link = next(iter(per_dev.values()))
        rev = (f"{link['dst_router_id']}->{link['src_router_id']}:"
               f"{link['nbr_intf_addr']}->{link['local_intf_addr']}")
        if rev not in by_id:
            findings.append(f"{lid}: missing reverse link {rev}")
    physical = {l["physical_link_id"] for per in by_id.values()
                for l in per.values() if l.get("physical_link_id")}
    if expected_nodes is not None and len(nodes) != expected_nodes:
        findings.append(f"node count {len(nodes)} != expected {expected_nodes}")
    if expected_directed is not None and len(by_id) != expected_directed:
        findings.append(f"directed link count {len(by_id)} != expected {expected_directed}")
    if len(by_id) != 2 * len(physical):
        findings.append(f"directed/physical pairing broken: {len(by_id)} directed, "
                        f"{len(physical)} physical")
    return {"cspf_ready": not findings, "findings": findings,
            "nodes": sorted(nodes), "node_count": len(nodes),
            "directed_link_count": len(by_id),
            "physical_link_count": len(physical),
            "sources": sorted(sources)}


def require_cspf_ready(report):
    if not report.get("cspf_ready"):
        raise TedValidationError(
            "TED gate closed: " + "; ".join(report.get("findings", [])[:10]))
    return report
