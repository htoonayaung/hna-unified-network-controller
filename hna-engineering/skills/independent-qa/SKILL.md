---
name: independent-qa
description: "Independently verify candidate SHA, test claims, parser correctness, API/UI behavior, failures and evidence for HNA acceptance; includes Nora role."
---
# Independent Qa
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Freeze requirements and candidate SHA; use separate clean environment, independently choose oracle and fixtures. Record base/head, tools, pinned versions, commands, code exit status. Verify source diff rather than only report. Run originally failing test unchanged first if applicable.
2. Separate test design, execution, static review and evidence-only review; do not label blocked tests PASS. Check negative assertions are for the specific intended reason (not passing because unrelated guard fails). Mutation or targeted fault injection should cause relevant test to fail; use fixtures/disposable runtime only unless separately approved.
3. Network gate: complete inventory, trusted host fingerprints bound to actual authenticated session, exact reverse endpoint/interface pairing, eight priority values, real collection IDs/timestamps, duplicate/replay rejection, latest required consecutive healthy cycles and failed latest cycle; stale/future/nonmonotonic data fail. Reconcile tunnel identity, head/tail, operational status and path with intent; allow legitimate down state to be represented truthfully. Test retention and disk thresholds. Live evidence must be collector-derived, not a caller-supplied label.
4. CSPF: independently compute and inspect expected paths/costs; validate constraints, disjoint physical links including reverse reuse, node-disjoint direct edge, unknown and insufficient bandwidth, no path, ordered waypoints. UI: actual interactions and API results; no synthetic-as-live display. Security: unauthenticated denied, authorized least privilege, no writes from read-only paths.
5. Classify findings: CRITICAL=unauthorized changes/access or severe safety violation; HIGH=incorrect path/data or bypassed gate/auth; MEDIUM=bounded reliability/UX/maintainability; LOW=minor. Report repro, expected/actual, evidence and acceptance criterion; no final PASS until all required criteria actually pass and blocking defects resolved. Review fix SHA and rerun relevant regressions.
