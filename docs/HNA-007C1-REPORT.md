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
  from HNA-007A live collection), normalized `contracts/ted_normalized.json`.
- Tests 4/4 OK (live R1, all-router consistency, parallel/missing-reverse/
  no-inference, unresolved+stale).

## Actual TED finding (blocker)
Collected TED section is truncated: only 6 directed links / nodes
1.1.1.1,1.1.1.2 present in every router fixture, last link bw[6]/bw[7]
absent (null, not inferred). Full R1-R10 TED needs recollection with
`terminal length 0` / larger capture buffer before CSPF use. Parser is
correct on present data; data completeness is the blocker.

## Burn-in 24 cycles explanation (HNA-007A2)
30 min, interval = 60s sleep AFTER each cycle + cycle 15.3-16.9s
=> effective period ~76s => 24 cycles (not 30), zero skipped/overlap,
every cycle ok=10/10 failed=0 skipped_backoff=[]. CPU ~0.05s/cycle,
RSS 19.8->21.0MB, DB 12KB->582KB (~24KB/cycle). Strict 60s cadence
requires scheduling from cycle start (noted, not hidden).
