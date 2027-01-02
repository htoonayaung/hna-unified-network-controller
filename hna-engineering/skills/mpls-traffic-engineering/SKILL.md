---
name: mpls-traffic-engineering
description: "Validate directed TED, RSVP-TE CSPF, ordered waypoints, excluded nodes, bandwidth, physical-link/node disjoint paths, and safe planning for HNA."
---
# Mpls Traffic Engineering
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Read approved graph/intent contracts. Use existing CSPF engine (NetworkX where already chosen); no duplicate planner. Normalize units explicitly (decimal kbps/Mbps or bps stored consistently). Assert all eight priority values finite, nonnegative and no larger than applicable capacity; missing values are unknown, never zero or unlimited by assumption.
2. Bind calculation to a fresh validated snapshot ID, trusted observations, platform capabilities and policy. Enforce priority 7/no preemption unless approved. Respect source/destination, ordered primary waypoints, excluded nodes/links and available bandwidth; exclude uncertain/stale/failed edges. Avoid cycles. Handle multigraph links explicitly.
3. For physical-link disjoint backup, exclude both directions of the same physical links of primary. For node-disjoint, exclude internal primary nodes AND primary physical links (including direct-link edge case). Do not silently fall back to overlapping routes. Return NO_FEASIBLE_PATH with reason; clarify whether backup is primary-first heuristic or joint optimization. Dynamic RSVP backup is not necessarily disjoint. RSVP-TE LSPs are unidirectional; reverse is separate.
4. Verify results edge-by-edge, costs, priority, constraints and deterministic tie-breaking. Test direct link reuse, asymmetric bandwidth, parallel links, absent/duplicate/reversed waypoints, no path, stale clock, future timestamps, partial graph, disjoint impossible and nonfinite input.
5. Keep compute separate from apply; candidate path only, no reservations or config applied. Later provisioning requires capability, owner approval, precheck, explicit plan, independent review, postcheck and rollback. Do not infer traffic steering just because LSP is up.
