# HNA-004D-A — Runtime & dependency verification

Author: Luna (Muse-01). Date: 2027-01-01. Base: HNA-004C PR #6 `06fb70f5`.
Environment: isolated venv only (uv-managed CPython 3.13.18, x86_64 Linux).
No deploy, no ESXi, no live router, no production access, no merge.

## Result

- Python **3.13.18** — approved dependency set installs and imports clean.
- HNA-004C tests: **22 ran, 22 OK, 0 failed, 0 skipped** (NetworkX installed).
- `uv pip check`: 46 packages, all compatible. No conflicts.
- No approved version silently changed. Notes below where a choice was forced.

## Direct pins installed (exact)

| Package | Version | Source of pin |
|---|---|---|
| fastapi | 0.168.4 | HNA-002 candidate |
| pydantic | 2.14.4 | HNA-002 candidate |
| networkx | 3.7 | HNA-002 candidate |
| sqlalchemy | 2.1.10 | HNA-002 candidate |
| psycopg[binary] | 3.3.11 | HNA-004A lock candidate |
| alembic | 1.20.1 | HNA-002 candidate |
| nornir | 3.6.1 | HNA-002 candidate |
| netmiko | 4.8.0 | HNA-002 candidate |
| nornir-netmiko | 1.1.0 | HNA-004A recommendation (not 1.0.1) |
| textfsm | 2.1.0 | HNA-002 candidate (see note) |
| httpx | 0.29.0 | test client (prior Luna run) |
| pytest | 9.2.0 | HNA-002 candidate |

Import smoke: fastapi/pydantic/networkx/sqlalchemy/psycopg/alembic/
nornir/netmiko versions as above; `nornir_netmiko` imports;
SQLAlchemy `postgresql.psycopg` dialect loads. PostgreSQL 18 server
behaviour still untested (no PG18 instance in this isolated env).

## Notes / forced choices (not silent)

1. Resolver first pulled transitive `textfsm==2.1.2`; pinned back to
   candidate `2.1.0`, still compatible. Lead to confirm at lock time.
2. `nornir-netmiko==1.1.0` used per HNA-004A (aligns netmiko>=4.8.0);
   HNA-002 candidate was 1.0.1. Lead decision still open.
3. Starlette TestClient emits httpx deprecation warning (httpx2 suggested);
   tests still pass. Record for lock decision.
4. Transitive set resolved 2027-01-01 (46 packages): starlette 1.11.2,
   pydantic-core 2.50.5, paramiko 5.1.0, cryptography 51.0.1,
   ntc-templates 9.4.1, anyio 4.17.0, etc. Full freeze in PR evidence;
   formal lockfile (uv.lock/requirements with hashes) still to generate
   in repo at P1 foundation, not certified here.

## Remaining blockers

1. Lead pin decisions: nornir-netmiko 1.1.0 vs 1.0.1, textfsm 2.1.0 vs
   2.1.2, newer fastapi/nornir releases noted in HNA-004A.
2. PostgreSQL 18 live smoke (connect, Alembic upgrade/downgrade) — needs
   isolated PG18, not done here.
3. Nora HNA-004D-B independent review; N08–N13.
4. P1 inputs + HIGH gate before any deployment.
