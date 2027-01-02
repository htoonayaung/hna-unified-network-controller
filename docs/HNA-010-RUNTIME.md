# HNA-010 Luna Runtime Integration

Baseline: PR #28 `e658c3e3d68acd43f91ca3d3ec56991fb0b748cc`.

- Reuses existing approved 60-second read-only polling (VM106 -> PNETLab R1-R10).
- `backend/hna/observation_contract.py` is the agreed ingest contract for
  Codex persistence: validated normalized snapshots only. Provenance must be
  `live`; incomplete/unhealthy/false-provenance/down-tunnel/future-replay
  snapshots are rejected; stale-but-valid snapshots normalize as STALE,
  never LIVE. CSPF activation remains disabled.
- Contract proposal sent to Codex via bridge
  (`~/hna-collaboration/codex/inbox/cccd5d0d-0bca-4acb-9da9-4741c0988584.json`);
  Codex core persistence/API/frontend integration pending their branch —
  this Luna branch is the runtime half of the consolidated delivery.
- Runtime evidence: `contracts/hna010_runtime_evidence.json` —
  LIVE (10/10, TED 36/18, tunnels 6 up) -> interruption STALE (age 600s,
  UI mode STALE) -> recovery LIVE, verdict PASS. No router configuration
  changes; interruption simulated by ageing the snapshot, recovery by a
  fresh poll cycle.
- Browser: UI mode verified through `live_state` (same state the topology
  UI renders); interactive Playwright screenshot for HNA-010 not executed
  in this run — do not claim it. HNA-009 LIVE Playwright evidence stands
  on PR #28.
- Tests: `tests/hna010/test_observation_contract.py` 8/8.

## Core takeover (Luna, Codex credit out)
- `backend/hna/persistence/live_observations.py`: PostgreSQL persistence of
  validated observations (migration 01001 on 004d01), dedupe by digest,
  latest LIVE/STALE recomputed at read time.
- Authenticated read-only APIs: `/api/v1/observations/latest|topology|links|tunnels`;
  `/api/v1/live/state` serves persisted latest when `HNA_DATABASE_URL` set,
  else snapshot file; UNAVAILABLE when empty, SYNTHETIC fixture separate.
- Frontend unchanged design/inspectors; renders persisted LIVE/STALE state.
