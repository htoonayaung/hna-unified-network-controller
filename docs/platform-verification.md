# HNA-004A — OSS verification evidence

Author: Luna (Muse-01). Date: 2027-01-01. Baseline main `b51abae3`,
HNA-004 design PR #3 (`58a0907d`), HNA-002 PR #1 (`675e5e1b`).
Method: primary registry metadata only — PyPI JSON API, npm registry,
Docker Hub API. **Nothing installed, run, deployed, or connected.**
Availability/metadata verified ≠ tested. No lockfile certified yet.

## 1. Candidate pins vs primary source (checked 2027-01-01)

| Package | HNA-002 candidate | Exists on PyPI | Latest on PyPI | requires_python | Python 3.13 artifact |
|---|---|---|---|---|---|
| fastapi | 0.168.4 | yes | 0.170.9 | >=3.11 | py3 wheel |
| pydantic | 2.14.4 | yes | 2.14.4 | >=3.10 | py3 wheel; pydantic-core cp313 manylinux wheels exist |
| starlette | (transitive) | — | 1.11.2 | >=3.11 | py3 wheel |
| uvicorn | (transitive) | — | 0.58.0 | >=3.11 | py3 wheel |
| nornir | 3.6.1 | yes | 3.7.0 | >=3.10 | py3 wheel |
| nornir-netmiko | 1.0.1 | yes | **1.1.0** | 1.0.1: >=3.8,<4.0; 1.1.0: >=3.11,<4.0 | py3 wheel |
| netmiko | 4.8.0 | yes | 4.8.0 | >=3.10,<4.0 | py3 wheel |
| textfsm | 2.1.0 | yes | 2.1.2 | unspecified | py2.py3 wheel |
| ntc-templates | 9.4.1 | yes | 9.4.1 | >=3.10,<4.0 | py3 wheel |
| networkx | 3.7 | yes | 3.7 | >=3.12, !=3.14.1 | py3 wheel |
| sqlalchemy | 2.1.10 | yes | 2.1.10 | >=3.11 | cp313 manylinux x86_64 wheel exists |
| alembic | 1.20.1 | yes | 1.20.1 | >=3.10 | py3 wheel |
| psycopg | (lock) | — | 3.3.11 | >=3.10 | py3 wheel (binary extra separate) |
| pytest | 9.2.0 | yes | 9.2.0 | >=3.10 | py3 wheel |
| paramiko (netmiko dep) | (transitive) | — | 5.1.0 | >=3.9 | py3 wheel |

All HNA-002 candidate pins exist upstream and admit Python 3.13.
Newer patch/minor releases exist for fastapi, nornir, textfsm,
nornir-netmiko — final pin choice is a lead/owner decision at lock time;
do not float.

## 2. nornir-netmiko finding (changes HNA-002 risk note)

- 1.0.1 (HNA-002 candidate): requires `netmiko>=4.0.0,<5.0.0`, no nornir
  bound declared.
- **1.1.0 is now latest**: requires `netmiko>=4.8.0`, `nornir>=3.5.0`,
  Python >=3.11. Metadata aligns exactly with netmiko 4.8.0 candidate.
- Recommendation: candidate-pin `nornir-netmiko==1.1.0` for isolated test;
  still untested. **Fallback unchanged**: direct Netmiko adapter in worker
  tasks (no plugin) if import/task test fails. Transport support still
  ≠ TE feature certification.

## 3. License evidence (PyPI `license_expression` / npm)

MIT: fastapi, pydantic, netmiko, sqlalchemy, alembic, pytest,
cytoscape.js (npm). Apache-2.0: nornir, nornir-netmiko, textfsm,
ntc-templates. BSD-3-Clause: starlette, uvicorn, networkx.
LGPL-3.0-only: psycopg. LGPL-2.1: paramiko (transitive via netmiko).
PostgreSQL License / BSD-2 (nginx) / PSF (python) per upstream projects.
Copyleft present only in psycopg/paramiko (library use, dynamic link);
record notices in SBOM at P1. This is metadata evidence, not a legal
inventory — generate from real lockfile.

## 4. Cytoscape.js (npm)

- `cytoscape@3.35.1` = latest dist-tag, MIT.
- Tarball: https://registry.npmjs.org/cytoscape/-/cytoscape-3.35.1.tgz
- Integrity: `sha512-Eq7vF+RzjDVmUrfm/FpgVHHhnHKEjHLhbLlvbLfsUnDYgQHZ3WoQzMUWPz5F5OCDSBmoobMmL5xGqvrPOmzcAg==`
- Vendor offline with this hash; no CDN (per D004-06).

## 5. OCI image digest candidates (Docker Hub, checked 2027-01-01)

Digests move when tags republish — re-verify and pin at build time.

| Image tag | Digest candidate | Tag updated |
|---|---|---|
| python:3.13-slim | sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f | 2026-12-23 |
| postgres:18 | sha256:6ffe8a1f493d046f17c6ba72238347d9b9c63bf90d1dd385ecee394942eaf8bc | 2026-12-26 |
| postgres:18-alpine | sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 | 2026-12-17 |
| nginx:1.30-alpine | sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce | 2026-12-14 |

All multi-arch incl. amd64. PostgreSQL 18 image volume mount
`/var/lib/postgresql` (PGDATA `/var/lib/postgresql/18/docker`) per
P1_FOUNDATION — verify at P1, not assumed from tag.

## 6. Python 3.13 / PostgreSQL 18 compatibility statement

- Metadata-level: every candidate admits Python 3.13; compiled deps
  (sqlalchemy, pydantic-core) publish cp313 manylinux x86_64 wheels.
  NetworkX 3.7 excludes only 3.14.1.
- PostgreSQL 18: sqlalchemy 2.1.10 + psycopg 3.3.11 are current lines;
  actual PG18 dialect/migration behaviour **untested** — needs isolated
  env smoke test (connect, Alembic upgrade/downgrade, job-claim query).
- Not yet verified: transitive resolution as one set (pip check),
  import/runtime behaviour, CVE scan, SBOM. Requires owner-approved
  isolated environment; no installation done in 004A.

## 7. Remaining blockers

1. Owner/lead pin decision: adopt newer fastapi/nornir/textfsm/
   nornir-netmiko 1.1.0 or keep HNA-002 candidates.
2. Isolated-env resolution + smoke tests (Python 3.13, PG18) — approval.
3. P1 inputs (VM/port groups/datastore/backup/NTP-DNS) — owner, private.
4. HIGH regression gate (Nora HNA-004B) before P1.
5. Public-repo hygiene: no deployment data/secrets in Git (D004-09).
