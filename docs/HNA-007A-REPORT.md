# HNA-007A Live Lab Discovery Report

One-time read-only discovery, R1 first then R2-R10, allowlisted show commands only.
No continuous polling, no router config changes, no production access.
Credentials were used transiently and are not stored in this repo.

## Per-router result (all sections ok: device/interfaces/ospf/ted/rsvp/tunnels)

| Router | Interfaces | OSPF FULL | RSVP ifaces | Tunnels (brief) |
|---|---|---|---|---|
| R1 | 11 | 2 | 2 | 2 heads, 2 tails |
| R2 | 9 | 4 | 4 | 4 midpoints |
| R3 | 9 | 3 | 3 | 4 midpoints |
| R4 | 10 | 4 | 4 | 1 head, 2 midpoints, 1 tail |
| R5 | 9 | 5 | 5 | 2 midpoints |
| R6 | 9 | 4 | 4 | 2 midpoints |
| R7 | 9 | 4 | 4 | 2 midpoints |
| R8 | 10 | 4 | 4 | 1 head, 1 tail |
| R9 | 9 | 4 | 4 | 2 midpoints |
| R10 | 11 | 2 | 2 | 2 heads, 2 tails |

OS: Cisco IOS 15.4(2)T4 (IOL) on all 10.
TE tunnels observed up/up: HNA-TE-R1-TO-R4, R1-TO-R10, R4-TO-R1, R10-TO-R1,
R8-TO-R10, R10-TO-R8. R3/R6 are midpoints (not empty, not SSH failure).

Fixtures: tests/hna007a/fixtures/r1..r10.json (sanitized golden, TED truncated),
live_sample.json (normalized schema 1.1, provenance=live).
