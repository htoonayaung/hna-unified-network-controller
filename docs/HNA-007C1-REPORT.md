# HNA-007C1 Directional TED Parser
Base PR #19 `1d198ae6`. No production/config access.
- `backend/hna/ted_parser.py`: parses Cisco `show mpls traffic-eng topology`;
  local/remote router+TE IDs, intf addresses, directional link_id,
  physical_link_id only when exact reverse exists, TE/IGP metric,
  physical/max-reservable global+sub kbps, allocated + unreserved[0..7]
  global/sub (kbps and bps), SRLGs, observed_at/stale/provenance.
  Missing bw/direction/identity never inferred (null + resolution_status
  resolved|missing_reverse|unresolved_endpoint). Parallel links distinct
  by interface addresses; asymmetric values preserved per direction.
- Golden fixtures `tests/hna007c1/fixtures/r1..r10_ted.json` (sanitized,
  live recollection), normalized `contracts/ted_normalized.json`.
- Tests 5/5 OK (live R1, all-router consistency, parallel/missing-reverse/
  no-inference, unresolved+stale, terminal-length output extract).

## TED truncation fix (recollection)
Root cause: non-interactive SSH exec hit IOS pager, TED truncated at
6 directed links / 2 nodes. Fix in `backend/hna/polling.py`:
interactive SSH session sends fixed session-local `terminal length 0`
before the allowlisted show command (not a config change; user commands
remain show-only), strips PTY echo/prompt/pager, pager fallback retained.
Recollected R1-R10 live from VM106: every router 10 nodes,
36 directed links, resolution_status resolved 36/36, physical_link_id
present 36/36, unreserved bw[0..7] complete (no nulls). Live transport
verified on R1: 35906 chars, 36 links, no --More--.

## Burn-in 24 cycles explanation (HNA-007A2)
30 min, interval = 60s sleep AFTER each cycle + cycle 15.3-16.9s
=> effective period ~76s => 24 cycles (not 30), zero skipped/overlap,
every cycle ok=10/10 failed=0 skipped_backoff=[]. CPU ~0.05s/cycle,
RSS 19.8->21.0MB, DB 12KB->582KB (~24KB/cycle). Strict 60s cadence
requires scheduling from cycle start (noted, not hidden).
