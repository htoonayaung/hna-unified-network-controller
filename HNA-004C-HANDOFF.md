# HNA-004C — first offline target implementation checkpoint
2027-01-01 | Lead | proposed branch lead/hna004-target-contract

**Not a P1 release. No merge authorization. No deployment, server, router, or external network operations.** No third-party packages installed. Historical sandbox untouched. This is an additive source ZIP relay, not a Git commit or complete repository archive. Apply only after confirming the named paths do not conflict with PRs #1–#5.

## Change log
- backend/hna/domain.py: strict UUID/bandwidth/priority constraints, scoped immutable synthetic topology, freshness and priority-7 eligibility.
- backend/hna/planner.py: NetworkX directed edge-node graph adapter, simple path, ordered required primary nodes, link/node-disjoint alternate, search-budget classification. No fallback graph algorithm. Dependency missing => 503.
- backend/hna/workflow.py: immutable plan digest, distinct scoped approver, fresh snapshot, synthetic backup bytes/checksum/restore evidence, fingerprint and recomputation guards. Requested alternate must be feasible for approval. NEVER creates operational job.
- backend/hna/api.py: ASGI test factory, injected synthetic sessions, explicit expiry, strict request schema, in-memory plan/approval state. No global ASGI instance, login, executor, production credentials or router access.
- tests/hna004c/: behavioral tests; no alteration of Nora's original historic regression assertions.

## Evidence
PR #5 files were directly reviewed. It targets historical sandbox classes and source strings; target tests must be adapted rather than pointing old tests at another folder. PR #4 exact pins and artifact hashes were not independently verified here. Reported commits: design 58a0907d, platform ae90d23d, QA 7d8706bd. No new commit made from this workspace.

Actual environment: Python 3.12.16, FastAPI 0.141.1, Pydantic 2.13.4, HTTPX 0.28.1. These are preinstalled test versions, NOT the approved Python 3.13 runtime or release pins. TestClient emits a deprecation warning. NetworkX missing; planner cases skipped, not passed.
Run from repo root: PYTHONPATH=backend python -m unittest discover -s tests/hna004c -v
22 tests, 18 passed, 4 skipped. Original historical sandbox: 15/15 pass (not remediation proof).
Guard tests inject synthetic recompute results, not evidence of actual NetworkX integration.

## Remaining gates (all open until independent evidence)
- N01 actual planner, parallel/directional edges, ordered waypoints, backup identity, search cap. Candidate/time checks only between generator yields; NOT a hard wall-clock timeout. Need bounded worker/process and adversarial large graph tests.
- N02/N03 input and eligibility passed locally; independently rerun with final packages.
- N04/N05/N06 isolated guard tests passed; end-to-end planning/approval tests with real planner and independently supplied evidence pending. Add request IDs, staging contract, audit, durable transactional state, race tests and real authentication before any P1 exposure. The restore flag is a test fixture, NOT actual backup restoration.
- N07 local eligibility tests passed; N08 parser contracts pending actual fixture/NTC integration; N09 independent audit anchor and database persistence pending; N10 test session enforcement only, real login/rate limiting/CSRF as applicable pending; N11–N13 UI/gateway/XSS pending.
- No PostgreSQL migrations, Compose deployment, real collectors or UI in this checkpoint. No real topology/credentials. No P1 pass.

## Handoff
Luna: create draft PR on lead/hna004-target-contract (or coordinate with lead if branch exists). Review PR #4 lock against new package needs. On an owner-approved isolated test environment only, use verified package artifacts, rerun all tests with NetworkX present, no skips; provide actual versions and logs. Do not install on NOC/office/homelab or merge. If any conflict, stop rather than overwrite.
Nora: adapt separate target tests to API/domain contract. Keep historical tests intact. Verify N01–N06 behavior (not source strings), including no preemption, role/scope, infeasible and stale evidence, expired session, duplicate approval, bypass attempts and absence of execute endpoint. Report pass/fail/blocked separately; return independent review. Do not mark N09–N13 done.
Lead: fix verified regressions, assemble P1 four-service foundation only after required gate and owner VM/scope approval.
Rollback: discard draft branch/additive files; no runtime or device changes exist.
