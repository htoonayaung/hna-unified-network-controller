# HNA-004 — Regression ownership and acceptance
Source: Nora's HNA-003 public draft PR #2 Files changed (report only). These are acceptance requirements, not implemented fixes. Original 15/15 tests pass but are insufficient. Reproduce against sandbox, add tests against new offline target; Nora reviews results independently. All HIGH must pass before real P1; promote security/unknown-data gates earlier than Nora's minimum because fail-open or stale state cannot safely be exposed. No test waiver without owner and lead decision.

| Finding | Severity | Required regression / remediation | Earliest gate |
|---|---|---|---|
| N01 waypoint loop | HIGH | ordered P1,P2 on diamond returns valid simple alternate or infeasible; never repeats PE1; bounded search | pre-P1 |
| N02 invalid input | HIGH | NONE/NONE, same endpoint, negative or noninteger bandwidth, priority -1/8 rejected structured 4xx; no exception | pre-P1 |
| N03 preemption | HIGH | priority 0 with 0 available at band 7 rejected (MVP both priorities 7 only); no preemption config | pre-P1 |
| N04 infeasible approval | HIGH | 200 Mbps impossible request cannot approve; reject expired/changed snapshot/plan hash | pre-P1 |
| N05 spoofed approver | HIGH | client approver field rejected, unauth 401, wrong role or requester 403, actor logged | pre-P1 |
| N06 backup/state drift | HIGH | missing/corrupt/unverified backup, wrong scope or changed config/diff blocked at approval; mock execute disabled | pre-P1; actual recovery P4 |
| N07 stale/unresolved | MEDIUM | stale/unresolved/conflict/unknown edges rejected or flagged and deployment blocked | pre-P1 offline; P2/P3 real parity |
| N08 parser | MEDIUM | error/truncated/unsupported/empty confirmed distinguished; malformed TE and Tunnel table not found are not empty | P2; fixture tests pre-P1 where supported |
| N09 audit | MEDIUM | persistence across restart; tamper/tail deletion detectable against protected independent anchor; missing anchor alerts | P1 restore gate; before any write |
| N10 auth fail-open | MEDIUM | required auth startup/config; no default token or browser client trust; session expiry/rate limit/CSRF and UI login | pre-P1 for gateway exposure |
| N11 UI/topology | LOW | sample counts and graph match data, select actual node, no static highlight presented as traffic | P3 |
| N12 Docker bind | LOW | gateway reachable only at approved mgmt address; api/db not published; verify persistence/egress on approved VM | P1 |
| N13 innerHTML | LOW | malicious fixture names safely render as text (no script/event execution), XSS tests | pre-P1 if UI exposed; P3 final |

Additional lead test gates: physical vs directed identity, parallel edge and backup; no false SRLG claim; API input validation/type limits, role scope, race on approval, restart reconciliation, denied production reachability (validate policy via safe test targets/rules, not probe production), no secrets in Git/logs. Regression code and command/output must be returned in separate QA PR. Reproduce failures against historical demo, keep it non-deployable. Mark fixes PASS only from actual execution against new implementation, not blueprint.
