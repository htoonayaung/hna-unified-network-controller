# HNA-005B Independent MVP Acceptance (Nora) — 2027-01-01
Evidence checked live: open PRs #1-#10. No HNA-005A or HNA-005C PR/branch delivered yet.
## Task A regression closure: FAIL/BLOCKED
- Node-disjoint fix NOT present in PR #10 head 4a51321 planner.py line 39: blocked physical only in link mode, empty set in node mode. Direct-primary reuse defect remains.
- Regression cases (direct reuse, no-alternate, parallel, multi-hop, infeasible-backup approval) in tests/hna005b/, assertions not weakened. Runtime BLOCKED on Nora host; Luna PR#7 run 9 OK/1 FAIL confirms defect.
## Task B deployment acceptance: BLOCKED
- No 005A container/Alembic/PostgreSQL deployment PR to test. Cannot PASS startup/health/restart/port-isolation/auth from inspection.
## Task C UI/API acceptance: BLOCKED
- No 005C UI PR delivered. Cannot PASS topology/click/visualization/states/XSS.
## Gate
Offline MVP acceptance NOT approved. Lab/production acceptance separate and not started. No merge.
