"""HNA-007C3 secure continuous polling runner (VM106 + PNETLab R1-R10 only).

Enroll pinned host keys once (explicit, prints fingerprints to verify
against router consoles):
  python3 -m hna.poll_runner --enroll-host-keys --known-hosts ~/.hna/known_hosts_lab
Run burn-in / continuous polling (60s start-to-start):
  HNA_POLL_ENABLE=1 HNA_LAB_USER=... HNA_LAB_PW=... \
  python3 -m hna.poll_runner --minutes 30 --interval 60 \
      --known-hosts ~/.hna/known_hosts_lab --out /tmp/hna007c2
Credentials come from environment only, never written to disk/repo/logs.
No router configuration, no production access, no live CSPF.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hna.polling import (Poller, ssh_transport, reconcile_tunnels,
                         enroll_host_keys, write_snapshot_atomic)

# 6 approved design intents. HNA-TE-R10-TO-R8 (Tunnel108) was missing from
# the original 5-intent list; evidence it is designed, not stray: Tunnel108
# interface + explicit HNA-T108-PRIMARY/BACKUP path options, symmetric with
# Tunnel810 (R8->R10). See docs/HNA-007C3-REPORT.md.
DESIGN_INTENTS = ["HNA-TE-R1-TO-R4", "HNA-TE-R4-TO-R1", "HNA-TE-R1-TO-R10",
                  "HNA-TE-R10-TO-R1", "HNA-TE-R8-TO-R10", "HNA-TE-R10-TO-R8"]

def devices():
    return [{"id": f"R{i}", "mgmt_ip": f"172.31.250.{i}"} for i in range(1, 11)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--out", default="/tmp/hna007c2")
    ap.add_argument("--known-hosts", required=True,
                    help="dedicated pinned known_hosts file (required)")
    ap.add_argument("--trust-registry",
                    help="hna.trust/1 registry; polling health/CSPF fail-closed "
                         "unless every device is console_verified")
    ap.add_argument("--retention-cycles", type=int, default=1440)
    ap.add_argument("--enroll-host-keys", action="store_true",
                    help="one-time explicit TOFU enrollment; verify fingerprints")
    a = ap.parse_args()
    kh = os.path.expanduser(a.known_hosts)
    if a.enroll_host_keys:
        fps = enroll_host_keys([d["mgmt_ip"] for d in devices()], kh)
        print("ENROLLED", json.dumps(fps, indent=1))
        print("Verify each fingerprint against the router console before polling.")
        return 0
    if os.environ.get("HNA_POLL_ENABLE") != "1":
        print("disabled: set HNA_POLL_ENABLE=1"); return 2
    user, pw = os.environ.get("HNA_LAB_USER"), os.environ.get("HNA_LAB_PW")
    if not user or not pw:
        print("missing HNA_LAB_USER/HNA_LAB_PW"); return 2
    if not os.path.isfile(kh):
        print("pinned known_hosts missing; run --enroll-host-keys first"); return 2
    registry = None
    if a.trust_registry:
        from hna.trust_gate import load_registry, verify_known_hosts
        registry = load_registry(os.path.expanduser(a.trust_registry))
        checks = verify_known_hosts(kh, registry)
        bad = {ip: c for ip, c in checks.items() if not c["match"]}
        if bad:
            print("trust gate closed: pinned key mismatch/missing", json.dumps(bad))
            return 2
        print("TRUST", json.dumps(checks))
    os.makedirs(a.out, exist_ok=True)
    poller = Poller(devices(),
                    lambda d: ssh_transport(d["mgmt_ip"], user, pw, known_hosts_path=kh),
                    interval=a.interval, max_concurrent=3, stale_after=180,
                    db_path=os.path.join(a.out, "polling.db"),
                    retention_cycles=a.retention_cycles, trust_registry=registry)
    def on_cycle(metric, n):
        print(f"cycle {n} {json.dumps(metric)}", flush=True)
        write_snapshot_atomic(os.path.join(a.out, "snapshot.json"), poller.snapshot())
    metrics = poller.run_scheduled(a.minutes, on_cycle=on_cycle)
    snap = poller.snapshot()
    snap["tunnel_reconciliation"] = reconcile_tunnels(snap["devices"], DESIGN_INTENTS)
    snap["burn_in"] = {"cycles": len(metrics),
                       "overruns": sum(1 for m in metrics if m.get("overrun_s", 0) > 0),
                       "healthy": snap["healthy"], "ted_summary": snap["ted_summary"]}
    write_snapshot_atomic(os.path.join(a.out, "final_snapshot.json"), snap)
    print("RECONCILE", json.dumps(snap["tunnel_reconciliation"]))
    print("BURN_IN", json.dumps(snap["burn_in"]))
    print("CYCLES", len(metrics), "METRICS", json.dumps(metrics))
    return 0 if snap["healthy"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
