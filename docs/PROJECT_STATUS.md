# HNA Unified Network Controller — Project Status

**Issued by:** Htoo (Project Owner) / ChatGPT (Lead Architect)
**Current milestone:** HNA-005 Offline MVP Functional Acceptance
**Repository:** https://github.com/htoonayaung/hna-unified-network-controller
**Current tested candidate:** PR #13, commit `cea8d9cf`
**Last updated:** 2027-01-01

GitHub is the single source of truth. This file is the authoritative
shared-state record; other docs link here instead of repeating it.

## Roles

| Responsibility | ChatGPT | Luna (Muse 01) | Nora (Muse 02) |
|---|---|---|---|
| Architecture & Roadmap | Lead | Support | Review |
| Backend & UI Development | Lead | Support | QA |
| GitHub Integration | Review | Lead | Review |
| VM Deployment | Plan | Lead | Verify |
| Runtime Testing | Review | Execute | Independent QA |
| Security Validation | Design | Implement | Verify |
| Release Approval | Recommend | — | Recommend |

Final approval: **Htoo only**. No merge to main and no production
deployment without his approval.

## Testing environment

- Host: Proxmox VM106 — `hnacontroller`
- Ubuntu 26.04.1 LTS, 4 vCPU, 4 GB RAM allocated
- Disk: 40 GB allocated, root LV 19 GB
- LAN IP: 192.168.100.241
- Tailscale IP: 100.126.104.76
- Lab interface: 172.31.250.100/24
- PNETLab devices: 172.31.250.1–10
- Project directory: `/home/hna/hna-mvp-smoke`
- Compose project: `hna-mvp-smoke`

Luna has authorized VM access through Tailscale. Tailscale access is
**not** router access and **not** production access; those scopes are
controlled separately.

## Completed and verified

- Python unit tests: 59/59 previously reported.
- Docker runtime: gateway, API, worker and PostgreSQL all healthy.
- Internal Docker network: true.
- PostgreSQL migration: current and head both `004d01`.
- Unauthenticated API request: HTTP 401.
- Browser access: successful through SSH forwarding.
- Interactive topology and router selection: working.
- Device Inspector: working.
- Synthetic tunnel intent table: working.
- Owner-performed browser CSPF tests: 3/3 PASS (see TEST_MATRIX.md).

## Known issues

- Docker internal-network gateway port publishing is not working.
- Temporary browser access uses SSH forwarding to gateway container
  IP 172.18.0.5:8080. This address may change.
- All current topology information is synthetic.
- Live router discovery is not enabled.
- Production authentication and durable application workflows are
  not completed.
- Independent final QA and P1 approval are pending.

## Next assignments

- **HNA-006A — Luna:** Platform, secure gateway access, OSS
  integration and Cisco read-only adapter.
- **HNA-006B — Nora:** Independent QA, regression tests, parser
  tests and safety verification.
- **HNA-006C — ChatGPT:** Core integration, normalized data model,
  discovery API and live topology UI.

## Mandatory restrictions

- Do not access or modify production NOC 10.0.44.2.
- Do not modify ESXi or Proxmox host configuration.
- Do not execute router configuration commands.
- Do not enable live device polling until the owner approves the
  specific read-only lab scope.
- Do not expose credentials or tokens in GitHub, logs or reports.
- Preserve existing VM files, services and rollback artifacts.
- No merge to main or production deployment without approval.

## Reporting

Concise reports: PR number, commit ID, actual test results,
independent review and remaining blockers. Source ZIP files are not
required unless specifically requested. Coordinate through Muse
Network; separate branches and draft PRs; no direct pushes to main.
