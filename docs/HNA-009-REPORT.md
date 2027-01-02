# HNA-009 Live Read-Only Controller Integration

Integration candidate consolidates PR #23 (`18ccd26c`, live qualification)
+ PR #25 (`8a2ca950`, Skill Pack v1.1) on their common base; no main merge.
Example acceptance manifest is NOT approval; no manifest pin claimed.

## Qualification fixes (runtime_qualification.py)
- Duplicate/replayed cycles rejected (cycle_id or fingerprint, replayed/out-of-order timestamps).
- Stale cycles (age >180s vs `now`), future timestamps, gaps >180s break consecutiveness.
- Live provenance + tunnel-UP requirements cannot be overridden by callers.
- Verdict uses LATEST consecutive healthy streak, not best-ever.
- Tunnel existence (bare name) != operational UP (`up`/`up/up` required live).

## Live API/UI (live_state.py, mvp.py, mvp_web)
- `GET /api/v1/live/state`, `/api/v1/live/devices/{id}`, `POST /api/v1/live/preview` (authenticated).
- Modes explicit: LIVE / STALE / UNAVAILABLE / SYNTHETIC (separate fixture endpoint).
- UI loads LIVE first, falls back to labelled SYNTHETIC only when UNAVAILABLE;
  router click, link inspection, tunnel UP state, mode banner.
- CSPF preview reuses cspf_adapter -> domain/planner on normalized live TED;
  activation disabled, refused when not LIVE. Vendor adapter preserved.

## Runtime evidence (2027-01-02, VM106 + PNETLab R1-R10, 60s read-only)
- 3 cycles 06:56/06:57/06:58 UTC, ok=10/10 failed=0, ~20s, overruns 0.
- TED 10 nodes / 36 directed / 18 physical; tunnels 6/6 missing=[] extra=[].
- Playwright (isolated runner, live snapshot): mode LIVE, R1 inspector,
  link R1->R6 cost 100 up/verified, tunnels up/up, CSPF preview
  Primary R1-R2-R3-R4-R10 metric 40, Backup metric 230, activation disabled.
  Screenshots: contracts/hna009-screenshots/ (01 topology, 02 router, 03 preview).
- STALE handling verified in tests + live age transition (see PR evidence).

## Tests
- tests/hna009 7/7 (replay, override, latest-streak, stale/gap, tunnel-UP,
  modes, CSPF live/refused-stale).
- Regressions: hna004c/004d(skipped=1)/005c/006a/006c/007a/007c1/007c2/007c3/
  008a OK; hna-engineering 42 OK.
- PRE-EXISTING FAIL: tests/hna007a2 test_cycle_ok_and_freshness (also fails
  on unmodified base; Nora-noted earlier). Not hidden, not PASS.

## Blockers / next
- Nora independent QA on exact candidate SHA.
- Acceptance manifest pin must come from lead/owner separately.
- Live CSPF activation, merge, deploy: owner approval required, not done.
- No production/10.0.44.2, router config, or secrets touched/published.
