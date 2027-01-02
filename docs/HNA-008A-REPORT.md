# HNA-008A — Live TED Runtime Qualification (OFFLINE)

Base: PR #22 `0296aa46`. **Live polling and browser runtime:
BLOCKED_POWER_OUTAGE** — VM103/VM106 offline (homelab power outage).
No VM access attempted. Fixture results below are NOT live qualification;
runtime qualification resumes only after owner confirms VM availability.

## Implemented offline
- `backend/hna/runtime_qualification.py`: evaluates recorded cycles
  fail-closed — complete R1–R10 source inventory, console_verified trust
  for all 10 (missing/unverified/mismatched registry can never yield a
  healthy snapshot), TED validation (36 directed / 18 physical, reverse
  pairing, freshness, conflicts via existing `validate_ted_sources`),
  tunnel reconciliation vs approved design intents (incl. Tunnel108;
  design_intents required — missing/empty intents or empty tunnel
  inventory fails), retention evidence required (missing/empty/partial/
  invalid retention fails, plus overflow bound), and live qualification
  requires cycle provenance source=live (fixture/synthetic/missing
  provenance cannot pass the live gate). CSPF consumption reuses existing
  `cspf_adapter`/planner engine; no duplicate engine, no activation.
- Verdict logic: 3 consecutive healthy cycles required; without live
  runtime the verdict remains `BLOCKED_POWER_OUTAGE` even on fixture pass.

## Evidence (actual runs)
- `PYTHONPATH=backend python3 -m unittest discover -s tests/hna008a -v`
  — 7/7 OK (3 fixture cycles healthy 10/10 trusted, 36/18; TOFU/missing
  trust FAIL; incomplete inventory + tunnel finding FAIL; retention
  overflow FAIL; missing/partial/invalid retention FAIL; missing/empty
  design_intents and empty tunnels FAIL; fixture/synthetic/missing
  provenance FAIL live gate, source=live PASS).
- Regression `tests/hna007c2` — 22/22 OK.

## Blocked / pending owner
1. 3 live polling cycles on VM106 — BLOCKED_POWER_OUTAGE.
2. Live retention/disk usage + sanitized live logs — BLOCKED_POWER_OUTAGE.
3. Browser runtime smoke — BLOCKED_POWER_OUTAGE.
4. Nora independent QA pending. No merge, no live CSPF activation,
   no router config, no production/NOC access.
