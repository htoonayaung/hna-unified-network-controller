# HNA-008A — Live TED Runtime Qualification

Base: PR #22 `0296aa46`, gate fixes `d422d143`.

## Live rerun 2027-01-02 (owner: lab nodes started, 11:19 Yangon)
**Verdict: PASS — 3 consecutive healthy live cycles** — evidence
`contracts/live_evidence_2027-01-02.json`, log
`contracts/live_driver_2027-01-02.log` (sanitized, no credential).
- Cycles 04:54/04:55/04:56 UTC, 60s start-to-start, each ok=10/10
  failed=0, duration ~20s, healthy=True, trust_gate=console_verified,
  trust checks match 10/10, all 6 sections ok on R1–R10.
- TED each cycle: 10 nodes, 36 directed / 18 physical, reverse pairing
  validated, findings=[].
- Tunnels: 6 observed = 6 design intents (incl. Tunnel108 R10→R8),
  missing=[], extra=[] — zero unexpected reconciliation findings.
- Retention: cycles_stored 1→2→3, limit 1440, db_bytes
  393216→761856→1130496; VM106 disk 19G, 8.6G used, 9.1G avail (49%).
- Provenance source=live each cycle; qualify_run PASS, best=3.
- CSPF: existing adapter/engine reuse prepared only, no activation.
- Browser smoke PASS (HTTP/UI, 2027-01-02 05:15Z): existing
  hna-mvp-smoke stack started on VM106 (preserved, compose up -d),
  gateway/api/worker/db all healthy. Health 200 OFFLINE_MVP
  auth_configured, index/css/js 200 (topology UI), unauth state 401,
  auth state 200 SYNTHETIC devices=10 links=36 tunnels=5. Evidence
  `contracts/browser_smoke_2027-01-02.json`. Host 8080 not published
  (internal network, known issue) — verified via gateway container IP
  from VM106 only, no external exposure. Screenshot
  BLOCKED_NO_BROWSER_BINARY. Nora independent QA pending.
  No merge/config/production/live CSPF.

## Live attempt 2027-01-02 (owner confirmed Lab back 11:08 Yangon)
**Verdict: BLOCKED_LAB_NODES_NOT_STARTED** — evidence
`contracts/live_attempt_2027-01-02.json`.
- VM106 reachable (Tailscale SSH, uptime 0 min at first check, disk
  19G/49% used, ens19 UP), pinned known_hosts + secure credential file
  present, trust registry console_verified 10/10, backend hashes match
  PR candidate. Qualification driver staged on VM106.
- PNETLab VM103 HTTPS 301 / ping OK, but R1–R10 ping FAIL 10/10, ARP
  FAILED, console ports 30001–30010 connection refused (repeated checks
  04:39–04:46 UTC) — lab nodes not started yet.
- 0 live cycles run; no fixture result presented as live qualification.
- Next: owner starts R1–R10 nodes in PNETLab GUI, then rerun 3
  consecutive read-only cycles. Browser smoke still pending runtime.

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
1. 3 live polling cycles — PASS (rerun above).
2. Live retention/disk — recorded above.
3. Browser runtime smoke — PASS HTTP/UI (above); screenshot blocked
   no browser binary.
4. Nora independent QA pending. No merge, no live CSPF activation,
   no router config, no production/NOC access.
