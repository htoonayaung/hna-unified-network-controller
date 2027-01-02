---
name: service-policy
description: "Define HNA service-aware traffic engineering for VRF users, DC, Internet, voice, EPC and L2VPN; translate intent into capability-aware dry-run policy."
---
# Service Policy
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Model service identity separate from path: tenant/VRF, ingress PE, attachment/interface/VLAN where applicable, source/destination prefixes, direction, traffic class/DSCP where trustworthy, service type and endpoint. Do not identify all traffic solely by customer IP; overlapping VRFs are common. Define precedence, defaults and conflict handling; longest-prefix and policy order must be explicit.
2. Distinguish L3VPN routing selection from L2VPN pseudowire/service binding. L2VPN uses service/attachment/remote PE identifiers, not IP prefix classification by default. EPC control/user planes and voice signaling/media may need separate policies; determine exact flows and SLAs with owner, never assume ports or guarantee latency without measurements.
3. Specify policy intent: bandwidth, required/excluded nodes, latency/jitter/loss limits if measurable, priority and backup disjointness. Distinguish per-flow/class QoS from aggregate RSVP reservations. Do not promise per-user reserved bandwidth or traffic placement merely by creating tunnel. Separate transport LSP from VRF/service steering and verify vendor/platform capability for binding.
4. Dry-run classify, resolve service endpoints, compute forward/reverse separately, display affected prefixes/services and no-feasible/unknown state. Simulate overlap, default internet route, stale paths, failure and rollback; no changes made. Reject unsafe ambiguity. Preserve tenant isolation and route-target policies.
5. Later approved provisioning requires vendor-specific verified command plan, precheck, candidate diff, owner approval, staged apply, forwarding and traffic-path verification, rollback. Not in existing read-only approval.
