# Handover — start here

A new agent should be able to continue from GitHub alone. Read in
this order:

1. [PROJECT_STATUS.md](PROJECT_STATUS.md) — shared state, roles,
   environment, known issues, next assignments, restrictions.
2. [BLUEPRINT.md](BLUEPRINT.md) — architecture blueprint.
3. [ARCHITECTURE.md](ARCHITECTURE.md) — short system map.
4. [ROADMAP.md](ROADMAP.md) and [DECISIONS.md](DECISIONS.md).
5. [TEST_MATRIX.md](TEST_MATRIX.md) — what is actually verified.
6. `AGENTS.md` (repo root) — working rules.

## Current point (2027-01-01)

- Milestone: HNA-005 Offline MVP Functional Acceptance.
- Candidate: PR #13, commit `cea8d9cf`, branch
  `lead/hna005-integration`. Draft PRs only; nothing merged to main
  without owner approval.
- Runtime: VM106 `hnacontroller`, Compose project `hna-mvp-smoke`
  in `/home/hna/hna-mvp-smoke`; all four services healthy.
- Next: HNA-006A Luna (platform/gateway/Cisco read-only adapter),
  HNA-006B Nora (independent QA), HNA-006C ChatGPT (core
  integration/data model/discovery API/live topology UI).

## Rules that do not change

- Owner Htoo gives final approval. ChatGPT leads architecture/core,
  Luna leads GitHub/VM deployment/runtime execution, Nora is
  independent QA/security.
- Separate branch + draft PR per agent; no direct main pushes.
- Never touch production NOC, ESXi/Proxmox host config, or router
  configuration. No live polling without owner-approved read-only
  lab scope.
- No credentials/tokens in GitHub, logs or reports.
- Report PR number, commit ID, actual test results, independent
  review and blockers. BLOCKED is not PASS. No source ZIP unless
  requested.
- Keep each fact in one authoritative file; link, do not copy.
