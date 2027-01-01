# HNA-004D-C — Core integration candidate
Date: 2027-01-01. Lead. Proposed branch lead/hna004d-core.
Base: local prior HNA-004C source; user reports PR #6 commit 06fb70f5. Remote checkout blocked by TLS certificate error; exact remote base not independently compared. This is an additive patch; no Git commit or PR created here.

## Scope
Offline/synthetic only. No router commands, credentials, SSH or network transport. No NOC or ESXi access. No package installation, database creation, migration run, or server launch. Existing 004C implementation and historic sandbox untouched.

- collectors/contracts.py and fixture_parser.py: typed environment/platform evidence, strict synthetic fixture parser, separate transport and parse status. Explicit empty transit table vs error/truncation/unsupported. TED capacity in bps; unknown priority capacities and unresolved identity retained. Only exact synthetic Cisco IOS profile, no vendor certification. Fixture parser is temporary; NTC/TextFSM and Nornir/Netmiko adapters still pending. Header-only tunnel table is confirmed empty only if fixture transport explicitly marks capture complete.
- collectors/api.py: mountable synthetic read-only observation router. Requires injected authenticated Actor dependency, scoped filter. Not mounted in prior API global application; authentication and database integration pending.
- persistence/audit.py: versioned audit events, subject digest, exact independently trusted checkpoint comparison. Detect tail deletion/reordering/rewritten event hashes against trusted anchor. Caller supplies anchor; no independent anchor service or key custody implemented. Missing or out-of-date anchor blocks repository writes. An append returns a candidate checkpoint, which is NOT trusted without external confirmation; crash between commit and checkpoint requires reconciliation (not yet implemented).
- persistence/schema.py, repository.py: PostgreSQL SQLAlchemy Core draft. Scoped synthetic snapshot, observation, event tables. Row locks serialize same-scope cooperative writers, transactional record+audit append, scoped snapshot read with audit digest binding. No actual DB tested. No append-only role enforcement, independent anchor custody, full inventory/enrollment foreign keys, retention, full normalized topology, jobs, durable plans/approvals or authenticated persistence API yet. verify_checkpoint verifies chain only; record reads verify corresponding subject digest. No external clients may use this until authorization and DB privileges are implemented.
- migrations/versions/004d01_fixture_persistence.py: draft initial migration; check repository has no migration head before merging or rebase revision. Downgrade is destructive: disposable isolated DB only, never production.
- tests/hna004d/: 16 tests (15 pass locally, 1 blocked SQLAlchemy absent). Prior HNA-004C regression rerun 18 pass, 4 blocked NetworkX absent; remote Luna reported 22/22 separately. Python 3.12.16/FastAPI 0.141.1/Pydantic 2.13.4 preinstalled, TestClient deprecation warning. No production package pins changed.

## Apply / review
From the local branch containing PR #6 commit, confirm all new paths absent and compatible with other agent PRs. Do not overwrite. Run git apply --check on the delivered patch, then git apply only if check passes. Review diff, run tests, open draft PR. Do not merge. If base differs, stop and send conflict list. Rollback: abandon only this draft branch/additive patch; no DB was touched.
Commands from repo root:
    PYTHONPATH=backend python -m unittest discover -s tests/hna004d -v
    PYTHONPATH=backend python -m unittest discover -s tests/hna004c -v

## Independent verification requested
Luna: check verified OSS pins, DDL compile and Alembic schema parity on approved isolated runtime. Add actual PostgreSQL transaction, concurrent writers, duplicate IDs, scope, restart, rollback, record mutation and crash/checkpoint reconciliation integration tests before any P1 claim. No connection to production or existing lab.
Nora: exercise malformed/partial parser inputs, unsupported platform, scoped read and audit chain tail deletion. Confirm external anchor trust is not falsely claimed. Review failure cases and record N08 (fixture-only local coverage), N09 (pure chain verification only; persistence/anchor custody blocked), N10 (injected auth scope only), and N11-N13 unchanged. Do not close findings from source inspections alone.
Lead: no P1 gate pass; real NTC collector, durable plans/approvals, auth, external anchor and deployment hardening remain.
