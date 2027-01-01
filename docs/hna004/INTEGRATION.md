# HNA-004 — Lead architecture integration, v0.4 draft
Date: 2027-01-01. Status: DESIGN READY FOR REVIEW; P1 BLOCKED. Parent blueprint v0.3 and its safety gates remain authoritative until owner approves this addendum.

## Evidence and scope
- Batch 001 archive and Batch 002 archive compared: 29 unchanged files, only docs/platform-compatibility.md added. Original sandbox tests rerun: 15/15 pass (fixture scope only). No dependency tests, Docker tests, live device tests, or production access.
- Luna HNA-002, reported commit 675e5e1b, draft PR #1. Reviewed attached report. Proposed versions/licenses require upstream artifact verification and resolution; no certified lockfile.
- Nora HNA-003, reported commit 7166308f, draft PR #2. Reviewed the public PR's Files changed view: one report, 44 lines, HIGH 6 / MEDIUM 4 / LOW 3. Checks: 0. Report distinguishes reported reproductions and code inspection; executable regression files were not attached to the PR. Do not claim independent certification from this report.
- PR references: https://github.com/htoonayaung/hna-unified-network-controller/pull/1 and https://github.com/htoonayaung/hna-unified-network-controller/pull/2
- The public repository is readable, not authorized for direct writes or confirmed merge. ZIP relay via Luna remains necessary for publishing this patch. Owner manages approvals. No remote commit made by lead.
- Archive baseline sha256: e01c78637acee50d0a47d6c86962b7b081043ba63ae9b77212c0360cc5a5274e.
- Do not commit real device addresses, credentials, logs, raw configs, production topology or backups to public Git. Keep deployment configuration outside Git. Before real lab/production integration, return the repository to private or use a separate private deployment repository. Review already published history for sensitive content; no history rewriting without explicit approval.

## Decisions proposed for owner signoff
D004-01: Python 3.13 (standard GIL-enabled slim Debian image) and PostgreSQL 18. Use newest compatible security-patched minor/patch verified at build, pinned OCI digest. 3.14 is fallback only after compatibility and explicit decision; no runtime version certificate yet. Python 3.13 support runs to Oct 2029; PostgreSQL 18 to Nov 2030 per upstream schedules, subject to change.
D004-02: FastAPI + Pydantic v2; synchronous SQLAlchemy + explicit psycopg3 dialect, Alembic migrations. Pick stable compatible SQLAlchemy line after resolution (2.0 fallback if Luna's 2.1 candidate fails); no floating runtime versions.
D004-03: Worker and API share one Python package. PostgreSQL stores authoritative inventory, telemetry observations, jobs and audit. PostgreSQL job table, separate lease/claim transaction; no Redis, Kafka or Kubernetes now.
D004-04: Nornir + Netmiko; test old nornir-netmiko plugin separately and use direct Netmiko adapter if incompatible. No arbitrary CLI or global legacy crypto.
D004-05: NetworkX (OSS) weighted graph; edge expansion for parallel links. Priority 7 only in MVP, non-preemptive check, strict ERO and backup constraints; see CONTRACTS.
D004-06: Cytoscape.js offline vendor asset and HNA existing dark minimal design; V1.2 source not present, request separately. No CDN, no unescaped device content. Do not use static mock path as measured truth.
D004-07: Four services: gateway, api, worker, db. P1 initial build offline/mock, worker egress disabled until independently verified and P2 authorized. ODL and Nautobot deferred, monitoring integrations not authorized.
D004-08: Sandbox frozen as non-deployable historical reference. Correct all HIGH findings in new offline target implementation and demonstrate regressions before real P1 infrastructure. Keep historical failures visible; do not claim fixed from design. If owner insists old demo remain runnable, fix separately and test before use; never promote its HTTP server as target.
D004-09: Owner approves PR merges, gate transition, and any live integration. No automatic publication of deployment settings.

## Build and verification sequence
P0.5 (offline implementation/validation, approval required): implement minimal contracts and target mock workflow; Nora supplies 13 named regressions against target (6 HIGH mandatory pass). Review scope before installing dependencies in approved isolated dev environment. No Docker or server deployment; no device writes. Add explicit tests for the remaining MEDIUM/LOW so defects are not carried forward (auth fail-closed and stale/unknown handling also required before P1 network opening); no operational execute handler.
P1 after P0.5 gate/owner signoff: only approved dedicated test VM, four services, verified resource/containers/ACL, installed artifact lock+SBOM, encrypted backups and isolated restore evidence. If a test involves network access, separate authorization and scope. P1 mock-only app must not contact device networks. P2 read-only collection follows owner approval. P3 path/UI live read-only verification. P4 single authorized lab tunnel, separate gate and tested rollback, not production. P5/P6 later. P7 separate production review.
No code changed in this HNA-004 design patch. No open issue automatically closed.
