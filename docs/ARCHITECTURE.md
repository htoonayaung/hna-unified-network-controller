# Architecture

Authoritative detail lives in [BLUEPRINT.md](BLUEPRINT.md); current
state lives in [PROJECT_STATUS.md](PROJECT_STATUS.md). This file is
the short map only — do not duplicate blueprint content here.

## Shape (HNA-005 candidate, PR #13 `cea8d9cf`)

Four Docker Compose services on VM106 (`hna-mvp-smoke`):

- **gateway** — Nginx, the only intended entry point.
- **api** — FastAPI backend (`backend/hna/`), MVP UI + API routes.
- **worker** — background foundation; router jobs disabled.
- **db** — PostgreSQL 18, Alembic migration head `004d01`.

Docker network is internal (`internal: true`); api/worker/db publish
no host ports. Known gap: gateway port publishing on the internal
network does not work yet — temporary browser access is SSH
forwarding to the gateway container (see PROJECT_STATUS.md).
HNA-006A owns the secure gateway access fix.

## Core modules

- `backend/hna/planner.py` — CSPF path computation (NetworkX),
  bandwidth/priority/waypoint/exclude constraints, link- and
  node-disjoint backup excluding primary physical links.
- `backend/hna/domain.py`, `workflow.py` — strict validation,
  approval hash/expiry/fingerprint, hash-chained audit.
- `backend/hna/collectors/` — parser contracts and fixtures;
  read-only only, no live polling enabled.
- `backend/hna/persistence/` — SQLAlchemy schema/repository,
  snapshot/observation persistence.
- `backend/hna/mvp.py`, `mvp_fixture.py`, `mvp_web/` — offline MVP
  with synthetic R1–R10 fixture topology and interactive UI.

## Safety boundaries

- Read-only first. Any future write path is
  preview → approval → verify → rollback.
- No router configuration commands. No live polling until the owner
  approves a specific read-only lab scope.
- Production NOC is never touched. ESXi/Proxmox host config is
  never modified by agents.
- No credentials or tokens in GitHub, logs or reports.
- Unauthenticated API requests return HTTP 401; production
  authentication is not yet completed.
