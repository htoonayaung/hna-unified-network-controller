# HNA-007C2 — Secure Live TED Pipeline

Base: PR #20 `e79504db`. Scope: VM106 + PNETLab R1–R10 (172.31.250.1–10) only.
No router configuration, no production/NOC access, no merge, no live CSPF.

## What changed
1. **Pinned SSH host keys** — `StrictHostKeyChecking=yes`, dedicated
   `UserKnownHostsFile` (required, per-host entry checked before dialing),
   `GlobalKnownHostsFile=/dev/null`. `StrictHostKeyChecking=no` removed.
   One-time explicit enrollment (`--enroll-host-keys`, TOFU accept-new into a
   throwaway file because ssh-keyscan cannot negotiate legacy ssh-rsa keys)
   writes the pinned file atomically (0600) and prints SHA256 fingerprints
   for out-of-band verification against router consoles. Polling never
   auto-enrolls; host-key mismatch fails as `host_key_mismatch`.
2. **Secure credential handling** — shared predictable `/tmp/hna_askpass.sh`
   removed. Per-session askpass helper in a private 0700 temp dir
   (unpredictable path, 0700 helper), deleted on exit. Password only in the
   ssh child environment; never on disk, argv, repo, or logs.
3. **Exact allowlists** — commands must match the six show commands exactly
   (no pipes/args/chaining); management IPs restricted to 172.31.250.1–10,
   validated in both `Poller` and `ssh_transport`.
4. **Incomplete output rejected** — output accepted only when the device
   prompt returns before the deadline; timeout/pager/missing prompt raises
   `IncompleteOutput` (status `incomplete`). Per-section completeness:
   device hostname+version, OSPF/RSVP headers, tunnels summary line, TED
   every link resolved with physical identity, TE metric, physical and
   max-reservable bandwidth, complete allocated/unreserved priority 0–7.
   Partial data is never `ok`; snapshot `healthy` requires every device,
   every section `ok` and fresh, otherwise `degraded` with last-known
   preserved and stale-labelled.
5. **TED parser integrated** — polling `ted` section now returns normalized
   directional TED (directed/physical link identity, priority 0–7 kbps+bps,
   source timestamp, freshness, provenance) plus node/directed/physical
   counts in snapshot `ted_summary`.
6. **60s start-to-start scheduling** — cycle starts are interval apart,
   never overlapping; overruns reported (`overrun_s`), next cycle starts
   immediately with no catch-up burst.
7. **Atomic snapshots + persistence** — snapshot JSON via temp file + fsync +
   `os.replace` + directory fsync. SQLite cycle write is one transaction
   (observations + cycle metric + snapshot row with SHA256 + healthy flag).
   PostgreSQL plan: `docs/PERSISTENCE_PLAN.md`.

## Evidence
- Host-key enrollment on VM106: 10/10 pinned, file 0600. Fingerprints in
  `contracts/host_key_fingerprints.json` (verify against consoles).
- Tests: `python3 -m unittest discover -s tests/hna007c2 -v` — 22/22 OK
  (10 new secure-pipeline, 7 polling regression, 5 TED regression).
- Live 1-cycle verify: ok=10/10, healthy=true, TED 10 nodes /
  36 directed / 18 physical links, tunnels 6 observed vs 5 intents.
- 30-minute burn-in: see `contracts/burn_in_evidence.json` (sanitized).

## Blockers / notes
- Fingerprints are TOFU-enrolled; owner should verify against router
  consoles (`show crypto key mypubkey rsa`) before trusting long-term.
- Nora independent verification pending. Live CSPF not activated.
