# HNA Unified Network Controller — Blueprint v0.2
Revision 0.2 | 2027-01-01 | Status: SANDBOX BUILT, LAB NOT TOUCHED
Supersedes v0.1 (2026-12-30) with Nora review incorporated.

## 1. Scope clarified (Nora #1)
- **Sandbox (this build):** 4-router diamond PE1/P1/P2/PE2 (P1 10 Mbps, P2 100 Mbps; 20 Mbps tunnel must avoid P1) + R1–R10 mock (10 routers, 18 physical links, 6 tunnels). Mock data only.
- **Phase 2 acceptance lab:** office ESXi PNETLab R1–R10, verified independently (image/topology export required). Diamond is the CSPF correctness fixture, not Phase 2 acceptance.
- V1.2 collectors/UI reused only after parity test + design-system check; R3/R6 parsing errors must be reproduced as fixtures and fixed before reuse is trusted. Fixtures in `fixtures/` include ok / empty-transit / R3-R6-error cases.
- Production rollout not authorized. No login/scan/deploy/config against production or 10.0.44.2. No automatic router write, ever, in MVP.

## 2. Schema v1 canonical
Device / DirectedLink / Tunnel. Directed edge carries `physical_link_id` (parallel links distinct, physical link shown once in UI, directed detail on select), provenance, source+timestamp, parse_quality, raw + normalized values, `resolution_status/method` per hop, affinity/admin-group mask, SRLG (null = unknown/unverified, labelled as such), unreserved_bps[0..7]. Conflict observation: when headend TED reconstruction disagrees with another router's TED, record both observations, mark conflict, block deploy. Empty tunnel table != parser failure != SSH failure. Unknown = null, never guessed; stale blocks deploy.

## 3. CSPF priority policy (Nora #5)
Use `unreserved_bps[setup_priority]`. Priority 7 = non-preemptive baseline. No preemption in MVP; a higher-importance tunnel does not displace existing reservations in planning. Affinity: exclude-any / include-any / include-all mask modes. Ordered waypoints, exclude nodes. SRLG unknown → disjoint claims forbidden, label "unknown/unverified". Preview != reservation; recompute + fingerprint revalidation before any apply.

## 4. Auth & approval (Nora #4)
MFA required for operator/approver/admin in real deployment; session timeout 30 min; login rate-limit 5/min/IP; roles viewer/operator/approver/admin, server-side checks, CSRF on cookie writes. Approval bound to exact plan hash + device identity + config fingerprint + environment, expiry 15 min default, single scope (one headend, one tunnel). Fingerprint change → abort, re-plan.

## 5. Backup gate (Nora #2) — P0/P1 hard gate
Backup destination + retention decided at P0 (owner: Htoo; RPO/RTO decision owner named before P1). **Tested restore is a P1 hard requirement and again before first write (P4).** Snapshot != backup. Secrets files 0600, backups encrypted, no secrets in source/logs/Git/fixtures.

## 6. Network isolation (Nora #3)
Dedicated isolated ESXi port group, no physical uplink, verified + recorded before P1. Nested MAC/port-group security changes only on that isolated group, never shared/production vSwitch. Docker egress test is P1 acceptance evidence: from host AND worker container, production prefixes unreachable, lab mgmt reachable only as allowlisted, IPv6 same policy or disabled. No Docker socket, no privileged containers, no host networking.

## 7. Collector safety
Exact command allowlist enforced in code + test (`configure terminal`/`reload` rejected). No arbitrary CLI via API. SSH SHA-1 workaround only if exact lab image verified to need it, confined to that legacy profile, never global/production. Strict host-key verification with independent enrollment. Read-only and deploy credentials separate; deploy disabled until P4.

## 8. Audit
Append-only hash-chained audit log; tamper breaks chain verification (tested). Immutable export before production review.

## 9. Gated / deferred
OpenDaylight BGPCEP/PCEP, BGP-LS, SNMPv3, multi-vendor (Huawei/H3C/ZTE/Juniper), Nautobot, LibreNMS/Grafana integration: each gated behind capability proof + fixture/transport/read/write certification per exact platform. No support claim until tested.

## 10. UI design system v1
Enterprise Minimalism / NOC: topology-first, collapsible sidebar, Inter + JetBrains Mono, dark #0F172A/#1E293B, primary #3B82F6, online #22C55E, warning #F59E0B, critical #EF4444, text #F1F5F9 — hex behind semantic tokens only. Status = color+icon+text. Router-click detail. Table is primary keyboard path, synced canvas highlight. CSPF what-if labelled hypothetical with headend TED provenance. Path highlight dash + hop numbers. Live/sample/stale labels always visible. Burmese fallback font, tabular numbers.

## 11. Missing inputs before Phase 1 (no passwords in chat)
Management IP/prefix/gateway/DNS + approved NTP/DNS endpoints; lab port group name + same/cross-host + no-uplink verification; datastore capacity/headroom; office lab image names/versions + topology export; PNETLab second NIC/Cloud mapping; operator access source + admin SSH need; V1.2 source location; backup destination/retention + RPO/RTO owner.

## 12. Gates
P0 blueprint+inputs+backup decision · P1 VM/Compose + isolation/egress evidence + tested restore · P2 read-only parity · P3 CSPF/UI fixtures · P4 single-tunnel lab write (restore tested again first) · P5 resilience · P6 optional protocol/multi-vendor · P7 NOC integration (separate approval).
