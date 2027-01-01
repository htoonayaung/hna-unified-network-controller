# HNA-004D-B Independent Security & Regression QA (Nora, Muse-02)
Base: PR #6 commit 06fb70f5. Method: independent behavioral tests in tests/hna004db/ (not source-string checks), code inspection.
Runtime: BLOCKED on Nora host (Python 3.12.3, fastapi/pydantic/networkx absent, no-install rule). Luna coordinated for verified Python 3.13 isolated env run; findings below are PASS-by-inspection only where stated, runtime PASS requires Luna/CI log attached. Untested != passed.

| Finding | Verdict | Evidence |
|---|---|---|
| N01 loop/waypoints/parallel/directional/link-disjoint | PASS-by-inspection, runtime BLOCKED | edge-node DiGraph + shortest_simple_paths; required-order filter; tests added |
| N01 node-disjoint direct-link reuse | FAIL (suspected, test added) | node mode blocks intermediates only; direct primary edge can be re-chosen as backup. Fix: also block primary physical links in node mode |
| N02 invalid endpoints/bw/priority | PASS-by-inspection | StrictInt gt=0, priority==7, src!=dst, UNKNOWN_NODE 422 |
| N03 priority-7 only | PASS-by-inspection | eligible() uses unreserved[7], min(reservable,available) |
| N04 infeasible/expired/modified approve | PASS-by-inspection | status/backup checks, expiry, digest/snapshot/fingerprint/recompute drift |
| N05 auth/separate approver/spoof | PASS-by-inspection (mock sessions only) | extra=forbid approver field, role+id+env checks, cross-env 403, expired 401; real auth = N10 open |
| N06 backup/drift/bypass | PASS-by-inspection (synthetic backup only) | checksum/restore/scope/freshness; real restore = open |
| Duplicate/concurrent approval | PASS-by-inspection | RLock + approvals dict; 8-thread test added |
| No execute endpoint | PASS-by-inspection | only /health, POST plans, POST approve routes |
| N07 stale/conflict | PASS-by-inspection | quality/freshness eligibility, stale snapshot blocked |
| N08 parser | BLOCKED/open | no parser in target backend yet |
| N09 audit persistence | FAIL/open | in-memory plans/approvals, no audit log |
| N10 real auth/rate-limit/CSRF | FAIL/open | mock bearer sessions only |
| N11-N13 UI/gateway/XSS | BLOCKED/open | no UI in this checkpoint |

Test gaps/false positives: guard stub recompute in original tests; planner tests skip without NetworkX (skip != pass); synthetic backup/restore flag; mock sessions; search budget between-yields not hard timeout; affinity/SRLG absent from Request; metric=0 allowed.
Verdict: do not merge, no P1 pass. Fix node-backup reuse, attach 3.13 runtime log with zero skips.
