"""HNA-007A2 burn-in / continuous polling runner (VM106 lab only).

Usage: HNA_POLL_ENABLE=1 HNA_LAB_USER=... HNA_LAB_PW=... \
  python3 -m hna.poll_runner --minutes 30 --interval 60 --out /tmp/hna007a2
Credentials come from environment only, never written to disk/repo.
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hna.polling import Poller, ssh_transport, ensure_askpass, reconcile_tunnels

DESIGN_INTENTS = ["HNA-TE-R1-TO-R4", "HNA-TE-R4-TO-R1", "HNA-TE-R1-TO-R10",
                  "HNA-TE-R10-TO-R1", "HNA-TE-R8-TO-R10"]  # 5 original intents (see report)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--out", default="/tmp/hna007a2")
    a = ap.parse_args()
    if os.environ.get("HNA_POLL_ENABLE") != "1":
        print("disabled: set HNA_POLL_ENABLE=1"); return 2
    user, pw = os.environ.get("HNA_LAB_USER"), os.environ.get("HNA_LAB_PW")
    if not user or not pw:
        print("missing HNA_LAB_USER/HNA_LAB_PW"); return 2
    ensure_askpass()
    os.makedirs(a.out, exist_ok=True)
    devices = [{"id": f"R{i}", "mgmt_ip": f"172.31.250.{i}"} for i in range(1, 11)]
    poller = Poller(devices,
                    lambda d: ssh_transport(d["mgmt_ip"], user, pw),
                    interval=a.interval, max_concurrent=3, stale_after=180,
                    db_path=os.path.join(a.out, "polling.db"))
    deadline = time.time() + a.minutes * 60
    cycle = 0
    while True:
        cycle += 1
        m = poller.run_cycle()
        print(f"cycle {cycle} {json.dumps(m)}", flush=True)
        with open(os.path.join(a.out, "snapshot.json"), "w") as f:
            json.dump(poller.snapshot(), f, indent=1)
        if time.time() + a.interval > deadline:
            break
        time.sleep(a.interval)
    snap = poller.snapshot()
    snap["tunnel_reconciliation"] = reconcile_tunnels(snap["devices"], DESIGN_INTENTS)
    with open(os.path.join(a.out, "final_snapshot.json"), "w") as f:
        json.dump(snap, f, indent=1)
    print("RECONCILE", json.dumps(snap["tunnel_reconciliation"]))
    print("CYCLES", cycle, "METRICS", json.dumps(poller.metrics))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
