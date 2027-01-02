# Independent QA — <ID>
Candidate SHA / base / source diff / test environment / reviewer:
Requirements and oracle independent of implementation:
For each check: ID | required | method (static, fixture, runtime, browser) | expected | actual | status | evidence | exit code.
Findings: severity, minimal repro, file/function or contract, impact, expected vs actual, fix acceptance case.
Coverage gaps and blocked prerequisites:
Fix re-review: exact new SHA, delta reviewed, relevant regression rerun.
Recommendation: PASS for named qualification / FAIL / BLOCKED / OFFLINE_CANDIDATE; no approval to merge/deploy. Report distinction between code reviewed, evidence reviewed, and independently reproduced.

Use pinned v1.1 acceptance manifest independently obtained from lead/owner. Record exact manifest SHA256, candidate SHA, actual commands/evidence and independent reviewer identity. Reject missing or downgraded check IDs, changed scope, unapproved pin, stale candidate and self-review. Validator output is a consistency signal only.
