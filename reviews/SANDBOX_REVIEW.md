# Imported sandbox review — 2027-01-01
Observed original tests 15/15 passed. HTTP localhost sample health, optional token login and authenticated API request passed. No Docker runtime test, browser visual test or live routers. Existing code is deliberately preserved.
Confirmed additional cases:
- Ordered waypoints P1,P2 on diamond: PE1→P1→PE1→P2→PE2 returned feasible; loop violation.
- Unknown same endpoint NONE→NONE accepted; negative bandwidth and priority -1 accepted; priority 8 raises IndexError.
- Higher-priority unreserved band accepted even when 7 has zero; not safe for declared no-preemption policy.
- Stale and unresolved edges accepted.
- Tunnel table not found classified empty; malformed TE header classified empty.
- Infeasible 200 Mbps plan accepted via approve API; client-supplied approver; backup/state validation missing.
- Audit tail removal undetected, in-memory history lost on restart.
- Synthetic R1–R10 topology has 18 links but differs from original lab. Combined API 14 devices/22 physical links/7 tunnels, UI static diamond.
- No auth when token unset; token-enabled UI has no login flow. Container loopback binding likely incompatible with published port (not runtime verified).
- No planned OSS stack, DB, actual device collectors; no deploy implementation.
Priority for P0: build reproducible regression report; plan target implementation instead of treating sandbox as production base.
