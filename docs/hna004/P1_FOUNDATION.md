# P1 foundation design and owner checklist (not a deployment manifest)
Confirmed office ESXi VM 8 vCPU/16 GB; 120 GB thin disk proposed only. OS Ubuntu Server 24.04 LTS. Two NICs with authorized management and isolated lab port group; lab no default gateway. Do not reuse home-lab addresses unless conflict-free and explicitly confirmed. Office topology/image versions TBD. No production access. Public repository may contain sample data only; private deployment config kept outside repository, no secrets in any relay.

| Service | Network | Initial resource planning |
|---|---|---|
| gateway Nginx | gateway/API internal A + management HTTPS bind | 0.5 CPU, 256MiB |
| api FastAPI | A + private DB B | 2 CPU, 2 GiB |
| worker | B + device network C ONLY after P2 enable | 3 CPU, 3 GiB |
| db PostgreSQL 18 | B only, no published ports | 2 CPU, 2 GiB |
Budget ~8 CPU and ~6+ GiB free for OS/headroom; actual limits/CPU measured. No ODL initially. C is NOT isolated by Docker bridge alone. Independent ESXi/physical ACL deny production, worker allowlist for lab only, Docker-aware firewall policy & IPv6, no routing/bridging to production, no host networking, no privileged/docker socket. P1 mock worker has no device egress. Publish only gateway on approved management IP and 443; host SSH administrator only. DB/API internal. Non-root least privilege, capabilities dropped where compatible, writable paths explicitly restricted, log limits, health checks, secrets via protected mounted files. PostgreSQL 18 official image volume mount /var/lib/postgresql (PGDATA defaults /var/lib/postgresql/18/docker), not old /var/lib/postgresql/data. Verify image digest and restore persistence after container recreation. Run migrations via one controlled migration task, no create_all schema setup in deployment.

## Build reproducibility
Resolve Luna's proposed pins against official PyPI/npm/OCI registry metadata in approved isolated dev environment; no blind pin adoption. Pin direct/transitive artifact hashes, images by digest, verify package availability and Python ABI, wheel/install/integration smoke tests, pip check (or equivalent), CVE/license/SBOM output, vendor Cytoscape with hash/license. Retain lock and exact digests and rollback prior image + tested DB restore/migration compatibility. No auto upgrades or unverified tags. Confirm versions for Nginx and PostgreSQL image variants, no guess. Sources: https://github.com/docker-library/docs/blob/master/postgres/content.md ; https://docs.docker.com/compose/how-tos/networking/ ; https://docs.docker.com/compose/how-tos/use-secrets/.

## Required before P1 — owner supplies privately, not in public repo
- [ ] P0.5 HIGH regression pass, independent review and owner HNA-004 decision approval.
- [ ] VM datastore available 120 GB and actual host headroom; confirm VM location/OS.
- [ ] Approved management port group/VLAN, IP/prefix/gateway, DNS/NTP; allowed admin source.
- [ ] Isolated PNETLab port group, same-host or dedicated approved VLAN and no production uplink; second NIC/Cloud mapping confirmed.
- [ ] Nonoverlapping lab management subnet and device allowlist (private), router image versions + redacted topology/CLI evidence.
- [ ] Backup destination, encryption/restore procedures, retention/RPO/RTO owner; not existing NOC without separate permission.
- [ ] Existing V1.2 UI source or owner approves original reimplementation; not a blocker for basic infrastructure, required before UI migration.
- [ ] Approve exact P1 work scope and isolation verification method; no scanning production or connecting actual routers at P1.
- [ ] Record public repo hygiene policy; no actual secrets/topology/addresses. Use private repo/storage for sensitive deployments.
P1 acceptance: health, authorized HTTPS only, login fail closed, no device egress, DB restart + restore in isolated environment, artifact lock/SBOM, evidence. No P2 until owner explicitly approves private lab scope.
