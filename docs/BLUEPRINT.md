# HNA Unified Network Controller — Consolidated Blueprint v0.3
Draft for owner approval; no implementation/production authorization. Incorporates prior HNA P0 plan and imported v0.2 sandbox review. Date: 2027-01-01.

## Product
Single HNA-branded dark topology-first UI, single auth boundary/API, one Compose project. Preserve the intended V1.2 minimal circular-node design; actual V1.2 source is not bundled and must be sourced from owner for migration. Initial lab: Cisco IPv4 RSVP-TE. Multi-vendor adapter contract designed from day one; certify capabilities per exact platform/version, not vendor name.

## Stack
- Nginx HTTPS gateway; FastAPI/Pydantic API; worker from same codebase; PostgreSQL + SQLAlchemy/Alembic.
- Nornir + Netmiko for SSH tasks; NTC/TextFSM for supported CLI templates; fixture-backed custom fallback only where missing.
- NetworkX for path computation; preserve directed and parallel link identity. Cytoscape.js for topology frontend. Reuse existing UI with actual source.
- OpenDaylight BGPCEP/PCEP and BGP-LS optional after capability test; Nautobot, LibreNMS/Grafana, extra queues deferred. No duplicate authoritative inventory.
- Versions and image digests pinned after compatibility test; dependency licenses recorded. No custom reimplementation of established capabilities without documented rationale.
- Initial Compose services gateway/api/worker/db. Private DB/API ports, restricted worker egress, mounted secrets, TLS, persistent data, health checks, backups, app RBAC, strict host key verification. No live connection in initial implementation.

## Infrastructure / scope
Dedicated office ESXi VM HNA-CONTROLLER-TEST: 8 vCPU, 16 GB; proposed 120 GB disk subject to capacity. 2 NICs: approved test management + isolated lab port group no production uplink; lab NIC no default gateway. Management address, VLAN, DNS, approved access, office PNETLab images/topology and backup destination TBD. Home and office networks not assumed identical. Verify container and host egress/IPv6 isolation, including no access to production; independent ACLs and Docker-aware filtering. 10.0.44.2 remains untouched. No production integration until separate approval.

## Data and path
Inventory, capability and credential reference; SSH separate from parser status. Directed edges: IDs, physical link ID, interfaces/address, metric, reservable bps, unreserved[0..7], affinity, SRLG (unknown distinct), provenance and timestamps, resolution/conflict. Keep parallel edges. Measured traffic != RSVP reservation. LSP configured vs actual ERO/RRO, state, priority, bandwidth, last poll. Unknown/stale/conflicting/unresolved data blocks deployment. Use exact CLI output fixtures; label synthetic data. Non-preemptive priority 7 baseline. Validate endpoints, bandwidth and priorities; reject duplicate/looping hops, check ordered mandatory waypoints, exclude paths, bandwidth, topology freshness, physical-link disjoint backup. Unknown SRLG does not imply SRLG-disjoint. Preview does not reserve. Avoid greedy segment traversal that causes repeated nodes. No automatic reroute.

## Workflow
Draft -> validate -> precheck/backup -> owner approval bound to plan/diff hash, identity, fingerprint, expiry, environment -> lock/revalidate -> execute one lab headend only -> verify -> success or recovery. No infeasible approval. Durable jobs and audit; reconcile unknown outcome, do not blindly retry. Narrow rollback with tested restore before first write. No autoroute on first test tunnel. User roles/permissions checked server-side, no client-declared approver identity. Real login mandatory before connected mode. Session expiry, CSRF, rate limiting, secrets, audit persistence; MFA requirement for privileged real deployment to be designed and verified. No exposed arbitrary CLI endpoint.

## Gate sequence
P0 architecture and owner inputs; P1 dedicated VM, Compose isolation and tested restore; P2 read-only device/CLI parity; P3 CSPF/topology/UI tests; P4 single lab tunnel deployment with approval and rollback; P5 resilience; P6 optional PCEP and multi-vendor certification; P7 production/NOC integration only under separate authorization.
Current status: P0 draft; sandbox is a reference only. No phase passed without owner signoff.
