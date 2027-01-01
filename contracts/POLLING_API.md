# HNA-007A2 Polling / Discovery Export Contract (for ChatGPT HNA-007C)

- Source: `backend/hna/polling.py` (Poller), `backend/hna/poll_runner.py`
- Sample: `contracts/discovery_sample.json` (normalized, schema 1.1, provenance=live)

## Poller semantics
- interval default 60s (configurable), max 3 concurrent device sessions
- SSH connect timeout 8s, command timeout 20s (bounded)
- overlapping cycles prevented (non-blocking lock; run_cycle returns None)
- per-device exponential backoff 60s→900s on failure, reset on success
- freshness: per-device + per-section age; stale threshold 180s
- last-known observation preserved on failure with `stale: true`,
  `last_status`, `last_error`, `last_attempt_at`
- error taxonomy: `ok` | `ssh_unavailable` | `parse_error` | `unsupported`
  (empty OSPF/tunnel result is `ok`, not a failure)
- metrics per cycle: duration_s, ok, failed, skipped_backoff, cpu_s, rss_mb, db_bytes
  (SQLite observations + cycles tables)

## Snapshot shape
`{schema, provenance, collected_at, stale_after_s, devices:[{id, mgmt_ip,
sections:{device|interfaces|ospf|ted|rsvp|tunnels:{status, collected_at,
data, error, stale}}}], freshness, metrics, tunnel_reconciliation}`

## Tunnel reconciliation
6 observed head-end tunnels vs 5 design intents; extra observed:
`HNA-TE-R10-TO-R8` (pair R8↔R10 both directions observed). No intent missing.
ChatGPT/owner to confirm whether R10→R8 is a 6th intent or lab residue.
