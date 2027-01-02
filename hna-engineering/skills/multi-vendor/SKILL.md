---
name: multi-vendor
description: "Design and test Cisco, Huawei, H3C, ZTE and MikroTik adapter capabilities, command matrices and normalized parsers without inventing platform support."
---
# Multi Vendor
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Identify exact hardware/OS family/version and firmware/license capability. Record support status as verified, unsupported, unknown, or not-tested per operation. Verify via authoritative vendor docs for that release and/or approved lab outputs; cite source/version in command matrix. Do not guess CLI or assume equivalent syntax. Do not conflate RSVP-TE, SR-TE, LDP, EVPN and MPLS VPN.
2. Define vendor-neutral interface: discover capabilities, collect inventory, adjacency, TED, tunnel observations, with explicit unavailable/error state. Keep transport, command allowlist, parsing, normalization and planner separate. No vendor command leaks into core planner or UI.
3. Prefer existing approved libraries and parser templates (e.g. Netmiko/NAPALM/Nornir/TextFSM/TTP) only if supported by tested device/version and pins/license approved. Do not add all tools by default. Unsupported parser or CLI returns structured failure. Commands must be single allowlisted read-only commands; deny separators, config mode, exec side effects or user-supplied CLI fragments.
4. Use sanitized golden fixtures per version, including empty, partial, changed format, pagination, malformed and unsupported output; expected JSON independently reviewed. Record observed fields vs inferred. Test lossless units and directionality. Keep capability matrix updated before enabling a new vendor.
5. No vendor write adapter enabled until separate approval and lab-supported rollback/postchecks. For MikroTik or other platforms lacking an operation, show unavailable and do not emulate it with a risky substitute.
