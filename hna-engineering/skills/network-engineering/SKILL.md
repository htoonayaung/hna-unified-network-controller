---
name: network-engineering
description: "Collect and validate network telemetry, OSPF/BGP/ISIS, MPLS, RSVP, VRF and L2VPN observations for HNA lab troubleshooting and discovery."
---
# Network Engineering
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Confirm scope, device management ID, platform, version, privilege, time sync and allowlisted read-only commands. Discover capability by actual lab output, not vendor branding. Do not enter configuration modes. Follow security-review for trust and credentials.
2. Collect sanitized raw command output and timestamp with source/device ID, command ID, parser version, duration and result status. Distinguish connection, authentication, unsupported command, parse error, empty valid table and no data. A transit router with zero tunnels is healthy if poll succeeded.
3. Correlate router IDs, interface identities, directed adjacencies (including parallel links), TED/OSPF metric, RSVP resource bandwidth priority vectors and operational LSPs. Do not assume reciprocity or symmetry of costs/capacities. Check physical link pairing with stable endpoints and interface IDs.
4. Track freshness using trusted collection timestamps and immutable cycle IDs. Partial, stale, conflicted observations are explicitly unknown/ineligible. Do not reuse old observations as fresh. Separate intent from observed state.
5. Verify counts and samples against raw output. Lab baseline is 10 routers, 18 physical links, 36 directed links; topology change is not auto-accepted as healthy. Do not hardcode baseline for other networks. Report uncertainty and source precedence.
