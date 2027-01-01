# Test Matrix

Current candidate: PR #13, commit `cea8d9cf`. Record actual results
only — a result not run is BLOCKED, never PASS. Status detail:
[PROJECT_STATUS.md](PROJECT_STATUS.md).

## Automated tests (Python 3.13.18, NetworkX 3.7)

| Suite | Result |
|---|---|
| tests/hna004c | 22/22 pass |
| tests/hna004d | 16/16 pass |
| tests/hna005c | 8/8 pass |
| PR #7 behavioral (Nora) | 13/13 pass |
| **Total** | **59/59, 0 fail, 0 skip** |

## Runtime verification (VM106, Docker Compose)

| Check | Result |
|---|---|
| gateway / api / worker / PostgreSQL health | healthy |
| Internal Docker network | true |
| Alembic current = head | `004d01` |
| Unauthenticated API request | HTTP 401 |
| Browser access via SSH forwarding | working |
| Interactive topology + router selection | working |
| Device Inspector | working |
| Synthetic tunnel intent table | working |
| Gateway host port publishing (internal network) | **not working** — known issue |

## Owner browser CSPF tests — 3/3 PASS

1. Standard: primary metric 40, backup metric 230.
2. Ordered R7,R5: primary metric 50, backup metric 240.
3. Ordered R7,R5 with R6 excluded: primary feasible,
   backup `NO_FEASIBLE_PATH`.

## Pending

- Independent final QA (Nora, HNA-006B) — not yet PASS.
- Secure gateway access fix + re-verify (Luna, HNA-006A).
- Parser/regression tests for Cisco read-only adapter (HNA-006A/B).
- P1 gate approval — pending owner decision and Phase 1 inputs.
- Live discovery tests — blocked until owner approves read-only
  lab scope. Current topology is synthetic.
