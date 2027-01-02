# HNA-007C3 — Final Trust & TED Gate

Base: PR #21 `d6f5cac1`. Scope: VM106 + PNETLab R1–R10 only.
No router configuration, no key regeneration, no production/NOC access,
no merge, no live CSPF activation.

## 1. Host-key verification (independent, trusted console)
Each router's general-purpose RSA key was read from its PNETLab console
(192.168.100.57 ports 30001–30010 = R1–R10, prompt hostname checked) with
read-only `show crypto key mypubkey rsa`. The DER public key was converted
to SSH wire format and its SHA256 fingerprint compared with the
TOFU-enrolled pinned key from HNA-007C2.
**Result: 10/10 match.** Evidence: `contracts/host_key_verification.json`,
registry: `contracts/trust_registry.json` (all `console_verified`).

## 2. Fail-closed trust gate (`backend/hna/trust_gate.py`)
Trust states are explicit: `tofu_enrolled` ≠ `console_verified`.
`require_console_verified()` raises unless every device is
console_verified; missing devices also close the gate.
`verify_known_hosts()` compares pinned fingerprints to the registry
(missing entry = mismatch). `poll_runner --trust-registry` refuses to
poll on pinned-key mismatch, and snapshot `healthy` is false unless the
trust gate passes (`trust_gate: closed` in snapshot).

## 3. TED consistency validation before CSPF
`validate_ted_sources()` cross-checks all 10 TED sources: duplicate
directed links, missing reverse links, physical pairing (36 directed /
18 physical), unresolved endpoints, missing TE/IGP metric or bandwidth,
incomplete priority 0–7 pools, kbps/bps unit mismatch, stale/missing
`observed_at`, and conflicting bandwidth/metric/identity for the same
directed link across sources. Recorded R1–R10 fixtures: **cspf_ready,
10 nodes / 36 directed / 18 physical, zero findings**. Any finding
closes the gate; nothing is repaired, inferred, or averaged.

## 4. Tunnel reconciliation incl. Tunnel108
Observed 6 head-end tunnels vs the original 5-intent list; the extra
`HNA-TE-R10-TO-R8` is designed, not stray: Tunnel108 interface exists
with explicit `HNA-T108-PRIMARY`/`HNA-T108-BACKUP` path options,
symmetric with Tunnel810 (R8→R10), 20 Mbps, priority 3/3, up/up.
`DESIGN_INTENTS` corrected to the 6 approved intents; reconciliation
now reports missing=[], extra=[].

## 5. Evidence
- `contracts/host_key_verification.json` — console vs TOFU fingerprints.
- `contracts/cycle_log_evidence.json` — sanitized cycle logs (007C2
  30-cycle burn-in raw summary; 007C3 live run note, see blockers).
- Tests: `PYTHONPATH=backend python3 -m unittest discover -s tests/hna007c3`
  **9/9 OK** (TED gate, trust gate, retention, CSPF adapter; engine deps
  pydantic 2.14.4 / networkx 3.7 pinned). Regression:
  `tests/hna007c2` **22/22 OK**.

## 6. Bounded retention, no silent truncation
Poller keeps newest `retention_cycles` cycles (default 1440 = 24h @60s),
pruning observations/cycles/snapshots in the cycle transaction
(`auto_vacuum=INCREMENTAL`). The old `json.dumps(...)[:200000]` silent
truncation is removed: payloads are stored whole with `payload_bytes` +
`payload_sha256`, and payloads over `max_payload_bytes` (5 MB) raise
instead of truncating. In-memory metrics list is bounded the same way.

## 7. CSPF adapter (fixture/offline only)
`backend/hna/cspf_adapter.py` converts validated TED into the existing
HNA-004C engine contracts (`hna.domain`/`hna.planner`) — no duplicate
engine. Deterministic UUIDv5 node/link/physical ids, TE metric,
max-reservable + unreserved[0..7] bps. It refuses TOFU trust and
conflicting/stale TED before computing. Fixture test: R1→R10 20 Mbps
FEASIBLE with link-disjoint backup. **Not activated live**; domain
`provenance` still only allows `synthetic`, so live provenance needs a
Lead contract extension before any live use.

## Blockers
- 007C3 live cycle run was started on VM106 with the trust registry,
  but VM106 became unreachable (connection closed) before the log could
  be retrieved — likely homelab power cut. Cycle evidence therefore
  rests on the 007C2 burn-in plus offline tests; re-run one live cycle
  when VM106 returns.
- Nora independent QA (HNA-007D) pending.
- Live CSPF activation: not approved, not done.
