# Batch <ID> — <role>
1. Source: repo/branch, base SHA, exact head SHA, PR link (or offline patch, no invented SHA).
2. Change log: actual changes and out-of-scope unchanged.
3. Tests: each criterion, required?, PASS/FAIL/BLOCKED/NOT_RUN, environment, command, exit code, counts, sanitized evidence reference. Fixture/runtime distinct.
4. Independent review: reviewer, SHA, static vs executed, findings and disposition; pending independently stated.
5. Remaining: blockers, severity, next bounded task, owner approval needed.
6. Artifacts: code link or ZIP + checksum only if repo inaccessible or requested; sanitized test logs and screenshots links. No duplicate ZIP by default.

Final verdict / scope: OFFLINE_CANDIDATE, FAIL, BLOCKED or PASS for specifically named qualification (not production approval). State whether production touched, writes attempted, merge/deploy attempted and live CSPF enabled. Do not claim unverified negative; if unknown, state unknown. PASS requires all required checks run and met on exact candidate, required independent execution complete and no blocking findings. Report unavailable tools or access plainly. No credentials in logs.
