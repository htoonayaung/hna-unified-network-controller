---
name: platform-engineering
description: "Build and test reproducible Ubuntu/Docker/PostgreSQL lab services, migrations, gateway, worker, polling and rollback with isolated networks."
---
# Platform Engineering
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Confirm lab VM scope and resources, existing services/ports/volumes, candidate SHA, config diff and owner runtime permission. No production or unrelated services. Use disposable compose project names, explicit nonoverlapping network/IPAM, least privilege and localhost gateway unless separately approved. Never expose backend or DB ports or use host networking simply to fix connectivity. Do not globally disable firewalls or TLS.
2. Use repository-approved pins (language, images, DB, dependencies), immutable digests where feasible, review licenses and security status. No silent upgrades. Build/test on actual versions; document exact commands and logs.
3. Validate config and migrations on disposable DB; test empty and existing DB, persistence/restart, rollback where supported, backup/restore. Never `down -v`, prune or delete an existing volume without specific approval and verified backup. Health endpoints must represent actual dependencies; readiness differs from liveness.
4. Poll using 60s approved lab scope, bounded concurrency/timeouts, no overlapping cycles, jitter/backoff, unique IDs, monotonic sequencing and real UTC timestamps. Scheduler errors must not fake success. Bounded retention and disk limits, measure disk headroom; stale on outage. No retries while owner says VM is off.
5. Verify compose service health, port bindings, network isolation, migration head, authenticated/unauthenticated behavior, restart, resource usage and browser with evidence. If blocked by power or missing runtime report BLOCKED; don't assume CI or localhost health implies browser quality. Rollback only approved disposable deployment.
