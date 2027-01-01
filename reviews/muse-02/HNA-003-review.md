# HNA-003 — Independent QA & Security Review (Muse-02 / Nora)

- Date: 2027-01-01
- Reviewer: Nora (Muse-02), relayed to GitHub by Luna (Muse-01) — Nora has no GitHub login yet; no credentials shared.
- Baseline: `main` @ `b51abae35ea6f256b5f3d2e234e847a4642bb01b` (Batch 001, starter v0.3)
- Scope: offline sandbox regression + security review only. No shared application code modified, no deployment, no production/live-device access.

## Evidence basis

- **Tested (actual run):** original sandbox unit tests — **15/15 OK**. Luna re-ran locally at relay time: `python3 -m unittest discover -s tests` → `Ran 15 tests … OK`, matching Nora's reported result.
- **Nora-reported (reproducible cases from her offline testing):** the HIGH/MEDIUM findings below marked *(reported)*. Exact reproduction inputs are noted where known; regression tests for each should be added under `reviews/muse-02/` before fixes land, and each finding re-verified by test before its gate.
- **Inspection (code reading, not runtime-verified):** findings marked *(inspection)*.

## Verdict

Sandbox is acceptable as a **demo / design fixture only — not a production base**. All HIGH findings must be fixed (with regression tests) **before P1**.

## HIGH

1. **CSPF loop violation with ordered waypoints** *(reported)* — Ordered waypoints P1,P2 on the diamond return a feasible path that revisits a node (PE1→P1→PE1→P2→PE2). A looped ERO must never be feasible. Fix: enforce simple-path (no node repeat) across waypoint segments; add regression test.
2. **Input validation missing** *(reported)* — Unknown/same endpoint (`NONE→NONE`) accepted; negative bandwidth accepted; priority `-1` accepted; priority `8` crashes with `IndexError`. Fix: validate endpoints exist and differ, bandwidth > 0, priority in 0–7; return structured 4xx errors, never crash.
3. **No-preemption policy unsafe** *(reported)* — A higher-priority unreserved band is accepted even when the declared no-preemption band (priority 7) has zero available. This can preempt existing tunnels contrary to policy. Fix: compute availability at the policy band; reject if insufficient.
4. **Infeasible plan approvable** *(reported)* — A 200 Mbps infeasible plan can be approved via the approve API. Approval must re-validate feasibility at approval time (hash + fingerprint + freshness), not trust plan creation.
5. **Client-supplied approver identity** *(reported)* — Approver identity comes from the client request, so anyone can approve as anyone. Fix: derive approver from authenticated session; enforce role (approver ≠ requester for production).
6. **No backup/state validation before approval/execution** *(reported)* — Approval does not check backup existence/readability or current device/config state. Fix: gate approval on verified backup reference and state fingerprint revalidation; abort on drift.

## MEDIUM

7. **Stale / unresolved links accepted** *(reported)* — CSPF accepts stale TED data and unresolved hops. Fix: reject or explicitly flag stale/unknown edges; block deploy on stale snapshot.
8. **Parser empty-vs-failure confusion** *(reported)* — "Tunnel table not found" and malformed TE header are classified as empty instead of parse failure. Empty (transit node, zero head-end tunnels) must stay distinct from unsupported/error/truncated. Fix: explicit result states with fixtures for each.
9. **Audit log not persistent / tail-removal undetected** *(reported)* — Audit history is in-memory (lost on restart) and removing tail entries is not detected by the hash chain. Fix: persistent append-only store; anchor chain head (count + head hash) outside the log.
10. **Auth fail-open** *(reported/inspection)* — When the token is unset, the API serves without authentication; with token set, the UI has no login flow. Fix: fail closed (refuse to start or require explicit dev-mode flag), add UI login, session timeout and rate-limit per blueprint v0.2.

## LOW

11. **Topology/UI mismatch** *(inspection)* — Synthetic R1–R10 topology (18 links) differs from the original lab; combined API exposes 14 devices / 22 physical links / 7 tunnels while the UI shows the static diamond. Label sample vs live clearly; reconcile counts.
12. **Docker unverified** *(inspection)* — Container loopback binding likely incompatible with published port; not runtime-verified. Verify in isolated container test before P1 acceptance.
13. **`innerHTML` escaping** *(inspection)* — UI builds markup with `innerHTML`; ensure all interpolated values are escaped to prevent XSS once real device data is rendered.

## Remaining / blockers

- Fix HIGH 1–6 with regression tests before P1; MEDIUM before any lab write path.
- Nora GitHub access still unavailable — relay via Luna (source/report only, no credentials) until owner provisions access.
- Phase 1 still blocked on missing inputs (management IP/port group, datastore, office lab image versions, backup destination) — unchanged by this review.
