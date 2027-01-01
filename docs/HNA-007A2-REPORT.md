# HNA-007A2 Continuous Lab Discovery Report

Base: PR #18 `f25cf69d`. Lab only (VM106 → PNETLab R1–R10 172.31.250.1–10).
No router config changes, no production access. Credentials via environment
only, never stored in repo/logs.

## Implementation
- `backend/hna/polling.py` — Poller: interval 60s default (configurable),
  max 3 concurrent sessions, SSH connect 8s / command 20s timeouts,
  overlap prevention, per-device exponential backoff 60→900s,
  per-device/per-section freshness, stale threshold 180s,
  last-known preserved with explicit stale labels,
  error taxonomy ok/ssh_unavailable/parse_error/unsupported
  (empty OSPF/tunnels = ok), cycle metrics (duration/CPU/RSS/DB bytes,
  SQLite observations+cycles).
- `backend/hna/poll_runner.py` — disabled unless `HNA_POLL_ENABLE=1`.
- Export for HNA-007C: `contracts/POLLING_API.md`,
  `contracts/discovery_sample.json` (normalized live sample incl. TED,
  RSVP bandwidth, tunnel details).

## Burn-in (VM106, actual run)
- 30 minutes, 24 cycles, interval 60s sleep + ~16s cycle
  (effective period ~76s — noted, not hidden).
- Every cycle: ok=10/10 devices, failed=0, skipped_backoff=[].
- Cycle duration 15.3–16.9s, CPU ~0.05s/cycle, RSS 19.8→21.0 MB,
  DB 12 KB→582 KB (~24 KB/cycle).
- All sections (device/interfaces/ospf/ted/rsvp/tunnels) ok on R1–R10.

## Tunnel reconciliation
6 observed head-end tunnels vs 5 design intents, none missing,
extra observed: `HNA-TE-R10-TO-R8` (R8↔R10 pair both directions up).
Owner/ChatGPT to confirm 6th intent vs lab residue.

## Tests
`tests/hna007a2` 7/7 OK Python 3.13 (allowlist, freshness/stale,
error taxonomy, last-known+backoff, no-overlap, reconcile, empty-OSPF).

## Blockers
- Nora independent QA pending (parent coordinates).
- Effective period 76s vs 60s target: schedule next cycle from cycle
  start if strict 60s cadence required.
- TED link extraction is partial (node count + raw size); full TED
  directional link parse remains for HNA-007C integration.
