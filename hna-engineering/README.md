# HNA AI Engineering Skill Pack v1.0
Portable repository instruction pack for Luna (Muse01), Nora (Muse02), and the lead architect. No runtime dependencies, credentials, router commands to execute, or application modifications are installed by importing this pack.

## Install once, use every batch
1. Unzip into a temporary directory. In a clean clone of `htoonayaung/hna-unified-network-controller`, identify the exact current integration candidate commit; do not assume `main` contains the stacked draft PRs. Review `git status --short` and stop if dirty. Create a dedicated branch from the agreed base.
2. Copy the whole `hna-engineering/` directory into the repo root. If it already exists, compare/merge manually; do not overwrite local changes. Existing root `AGENTS.md`, docs and workflows must be preserved. Append the short pointer in `ROOT_AGENTS_ADDENDUM.md` to root `AGENTS.md` only after checking for contradictions. If absent, create it with that pointer. Do not copy the pack's sample files over existing project files.
3. Review `git diff --stat`, `git status --short`, and all staged changes. Commit only this directory and the intentional pointer. Open one docs-only PR, with no auto-merge. Use a private branch/local secure evidence for sensitive lab details: the HNA repo is public.
4. Paste the relevant bootstrap text in `agents/luna/BOOTSTRAP.txt` / `agents/nora/BOOTSTRAP.txt` into each Muse agent's persistent instructions if supported, otherwise paste once at the start of each session. If the Muse product supports native skills, import the individual `skills/*` directories using its documented feature; native import has not been verified. GitHub files do not automatically become an agent's system prompt.
5. Ask each agent to acknowledge the exact commit, role, scope, loaded skill paths, prohibited actions, and remaining blockers. If it cannot fetch the repo, upload the same ZIP to its local workspace and give the commit separately. Stop work on a mismatched base.

## Validation (local, no network or third-party dependencies)
From repository root:
```sh
python3 hna-engineering/tools/check_report.py hna-engineering/examples/sample-offline-report.json
python3 -m unittest discover -s hna-engineering/tests -v
```
The validator checks the shape and consistency of reports, not the truth of agent claims or adequacy of a release. Never mistake a valid report for approval. It rejects inconsistent/false PASS declarations: a `PASS` verdict requires `live_required` and `independent_required` true, a required runtime PASS, an independent executed review, no FAIL/BLOCKED/NOT_RUN check (required or not), and no placeholder SHA/evidence — flipping the flags to `false` does not bypass the gates; offline results must declare `OFFLINE_CANDIDATE`. It also rejects self-review: the independent reviewer must differ from the report role/author/implementer, including known aliases (Luna/Muse-01, Nora/Muse-02, Lead/ChatGPT). The offline test suite currently has 23 tests.

## Current HNA checkpoint (2027-01-02, historical handover only)
This pack was imported into draft PR #24 (`muse-01/hna-engineering-skill-pack`, initial head `ed786006bdfa54efb3dbf462a8bde39c78ef1c5f`) on top of the HNA-008A offline candidate PR #23 (head `d422d1438640432ad5cdda15b81670eb264b63a8`, offline 7/7 + regression 22/22). It is not merged; do not re-import a duplicate copy — work from the PR #24 branch. Nora's independent review of PR #24 found validator false-PASS and self-review gaps plus this stale README; those are addressed in the follow-up commit on the same branch. VM103/VM106 power outage still blocks live cycles, browser QA and independent runtime reproduction (`BLOCKED_POWER_OUTAGE`); resume only after the owner confirms VM availability. Refresh actual repo state before executing any next batch. See `references/current-handoff.md` for specific gate gaps. No production access or router changes authorized by this document.

## Reusable scope
HNA MPLS-TE is the initial use case. For DMS NOC or any other project, create a separate scope and asset allowlist, and use those approved project constraints. Never inherit HNA's lab approval across projects.
