---
name: git-workflow
description: "Coordinate shared HNA repository, stacked PRs, branch ownership, exact SHA evidence, change review and clean integration handover."
---
# Git Workflow
Follow shared project rules and assigned role; this skill grants no additional authority.

1. Confirm current repo/branch and exact candidate: `git status --short`, `git rev-parse HEAD`, `git log -1 --format=%H`, inspect remotes without leaking credentials. Fetch only approved remote when available, never disable TLS verification. Resolve stacked PR parents before work; main may not contain candidate. No changes if wrong base/dirty unrelated worktree.
2. Each role uses own branch/worktree. Never edit another agent's active branch without coordination. Keep one bounded batch PR; no force-push or automatic merge. Stage explicit paths, review diff, check for secrets and public-safe fixtures. Never `git add -A` blindly. Do not publish unreviewed secrets or raw production data.
3. Attach exact candidate SHA, base, PR, test commands + actual exit/status, sanitized evidence and remaining issues. Update handoff once per batch. Any new commit requires delta review and targeted rerun; QA must name reviewed SHA.
4. Lead reviews dependency chain and proposes a consolidated candidate after critical gaps close. Integrate only with owner permission; preserve authorship/history, report conflicts and re-run full acceptance on integration SHA. Avoid redundant draft PRs and no-op batches. If access fails, supply reviewed patch/ZIP with hash/base SHA; do not fabricate commit ID or push status.
5. Use `templates/TASK.md`, `templates/BATCH_REPORT.md`, `templates/INDEPENDENT_REVIEW.md` and optional report checker. Tool success is not verification of actual device state.

6. When using v1.1 report checking, freeze the acceptance manifest on exact candidate SHA and have lead/owner communicate its digest independently. Do not recompute an approval digest from a reporter-modified file. Candidate change requires a newly approved pin and relevant rerun. Skill-pack updates use one scoped PR; compare hashes to previous version, preserve unrelated local skills, and verify fresh-session discovery.
