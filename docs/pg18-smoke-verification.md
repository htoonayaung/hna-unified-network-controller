# HNA-004E-A — PR7 regression + PostgreSQL 18 smoke

## Nora PR #7 unmodified vs PR #6 (Python 3.13.18)
Ran 10 tests: 9 ok, 1 FAIL confirmed:
`test_node_disjoint_backup_direct_link_not_reused` — backup edge_ids == primary edge_ids (direct link reused). Raw log attached in report.

## PostgreSQL 18.6 disposable smoke (PR #9 schema/repository)
- Server: PostgreSQL 18.6, isolated socket-only instance, Python 3.13.18 client
- Alembic: no env.py in repo — migration 004d01 upgrade() applied via MigrationContext OK. BLOCKER: standard `alembic upgrade head` not runnable until env.py added.
- Snapshot record/readback OK; observation record OK
- Duplicate rejected IntegrityError, rollback verified (counts unchanged)
- Stale anchor rejected IntegrityFailure
- Environment isolation: env2 empty verify True, cross-env False
- Concurrent writers same anchor: 1 ok, 1 IntegrityFailure (serialized)
- Audit tamper: verify False (detected)
- Restart persistence: snapshot count preserved after pg_ctl restart
- Backup/restore: pg_dump -Fc + pg_restore to new DB, counts match

## Blockers
- Node-disjoint backup bug (PR7 FAIL) must fix before P1
- Alembic env.py missing
- P1 gate not passed
