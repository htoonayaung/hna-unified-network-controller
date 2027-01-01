# HNA-005A verification
- Planner: primary physical links excluded in link- and node-disjoint modes.
- Alembic env.py + alembic.ini added; `alembic upgrade head` executed against disposable PostgreSQL 18.6: tables hna_environment/hna_snapshot/hna_observation/hna_audit_event, version 004d01.
- Tests Python 3.13.18: HNA-004C 22/22, HNA-004D-C 16/16, PR #7 behavioral 13/13 (node-disjoint now passes).
- API health (TestClient): OFFLINE_PLATFORM, operational false. Worker heartbeat disabled.
- Compose: gateway/api/worker/db; only gateway publishes 127.0.0.1 port.
- BLOCKED: Docker runtime unavailable in sandbox (docker: command not found), so compose build/startup not executed. API entrypoint is health-only until Lead provides operational app factory.
