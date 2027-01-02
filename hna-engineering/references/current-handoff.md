# Historical handoff — refresh against current GitHub before work
Observed Jan 2, 2027: PR #23 draft, head d422d1438640432ad5cdda15b81670eb264b63a8, base PR #22 0296aa46. Report claimed 7 offline tests and 22 regression tests passed. GitHub checks absent at review. No independent live execution by lead. VM power outage; owner said to wait for VM restoration. Do not poll now based on this file.

Next consolidated qualification acceptance (proposed; not an assignment):
- Reject repeated cycle IDs even if records are copied; require latest three unique fresh healthy cycles, sequence/interval tolerance defined; latest failure cannot pass using an earlier best streak.
- Collector-derived provenance and trusted runtime metadata; `source=live` alone or user override is insufficient. Test fixture relabel and optional bypass explicitly.
- Trust registry required and verified at actual SSH session; reject partial or inconsistent TED, incorrect reverse pairing, incomplete priority vector and stale observation. Ensure adapter doesn't label observed data synthetic or unknown data up.
- Compare operational tunnel observations with design intent (head, tail, state, path when available), not name set alone; known six live tunnels vs five originally listed must be reconciled with current approved design, not silently assumed.
- Check bounded retention and measured disk headroom, with threshold agreed for VM106. Distinguish browser RUN from actual browser PASS.
- Run independent tests with relevant failure reason, not unrelated blocked provenance dominating. Three fresh lab cycles + browser smoke + full regression on exact SHA only when owner confirms availability. Live CSPF preview activation, deploy, merge and config changes remain approval gates.
