# HNA-004B regression contract (Nora Muse-02, relayed by Luna)

Executable cases for N01–N13 from HNA-003 / docs/hna004/QA_GATE.md.
Tests assert REQUIRED behaviour: historical sandbox = expected FAIL,
future implementation = must PASS. HIGH N01–N06 mandatory pre-P1 gate:
H1 waypoint loop, H2 NONE endpoint, H3 negative bandwidth,
H4 priority -1/8, H5 no-preemption, H6 infeasible approve + approver session.

Run: `python3 -m unittest discover -s reviews/muse-02/regressions -v`

## Actual run vs historical sandbox (2027-01-01, Luna relay execution)
Ran 15 tests — FAILED (failures=12, errors=1). Passing: N07 stale-link
exclusion, N08 parser empty-vs-error, N12 Docker localhost bind.
Failing as expected: N01 loop path, N02 NONE/negative/priority-1 accepted
(priority 8 = IndexError crash), N03 preemption via band 0, N04 infeasible
approvable, N05 client-supplied approver, N06 no backup gate, N09 audit
tail-deletion undetected, N10 auth fail-open, N11 static UI map, N13 innerHTML.

No shared code modified, no deploy/merge/live access. Fixes PASS only when
executed against new implementation, not blueprint.
