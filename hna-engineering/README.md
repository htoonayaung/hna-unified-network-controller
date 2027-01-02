# HNA AI Engineering Skill Pack v1.1
Portable repository instruction pack for Luna (Muse01), Nora (Muse02), and the lead architect. No runtime dependencies, credentials, router commands to execute, or application modifications are installed by importing this pack.

## Upgrade from v1.0
Read UPGRADE_v1.1.md first. Do not reinstall unchanged skills or overwrite existing persistent instructions. The report format is deliberately incompatible with v1.0.

## Fresh install (only if not already configured)
1. Unzip into a temporary directory. In a clean clone of `htoonayaung/hna-unified-network-controller`, identify the exact current integration candidate commit; do not assume `main` contains the stacked draft PRs. Review `git status --short` and stop if dirty. Create a dedicated branch from the agreed base.
2. Copy the whole `hna-engineering/` directory into the repo root. If it already exists, compare/merge manually; do not overwrite local changes. Existing root `AGENTS.md`, docs and workflows must be preserved. Append the short pointer in `ROOT_AGENTS_ADDENDUM.md` to root `AGENTS.md` only after checking for contradictions. If absent, create it with that pointer. Do not copy the pack's sample files over existing project files.
3. Review `git diff --stat`, `git status --short`, and all staged changes. Commit only this directory and the intentional pointer. Open one skill-pack-only PR, with no auto-merge. Keep sensitive lab evidence in a separate private location, not in any branch of the public HNA repo.
4. Paste the relevant bootstrap text in `agents/luna/BOOTSTRAP.txt` / `agents/nora/BOOTSTRAP.txt` into each Muse agent's persistent instructions if supported, otherwise paste once at the start of each session. If the Muse product supports native skills, import the individual `skills/*` directories using its documented feature; native import has not been verified. GitHub files do not automatically become an agent's system prompt.
5. Ask each agent to acknowledge the exact commit, role, scope, loaded skill paths, prohibited actions, and remaining blockers. If it cannot fetch the repo, upload the same ZIP to its local workspace and give the commit separately. Stop work on a mismatched base.

## Validation (local, no network or third-party dependencies)
From repository root:
```sh
python3 hna-engineering/tools/check_report.py hna-engineering/examples/sample-offline-report.json --manifest hna-engineering/examples/sample-acceptance-manifest.json --manifest-sha256 "$(cat hna-engineering/examples/sample-manifest.sha256)"
python3 -m unittest discover -s hna-engineering/tests -v
```
The supplied manifest is an illustrative demo only, not owner approval. Its output is DEMO_ONLY even for a consistent PASS claim. For real work, the lead/owner freezes the manifest for the exact candidate SHA, sends its digest independently of the reporting agent, and Nora checks actual evidence. See references/acceptance-manifest.md. The validator checks consistency, not evidence authenticity, identities, live freshness, or adequacy of a release. A valid blocked report exits 0; --require-pass exits 2 for non-PASS or demo. Never mistake validity for approval.

## Current HNA checkpoint (2027-01-02, historical handover only)
Latest observed draft was PR #23, HNA-008A, head `d422d1438640432ad5cdda15b81670eb264b63a8`. Offline qualification reported 7/7 and regression 22/22; lead static review was not an independent runtime test. VM power outage stopped live cycles/browser/independent reproduction. Refresh actual repo state before executing any next batch. See `references/current-handoff.md` for specific gate gaps. No production access or router changes authorized by this document.

## Reusable scope
HNA MPLS-TE is the initial use case. For DMS NOC or any other project, create a separate scope and asset allowlist, and use those approved project constraints. Never inherit HNA's lab approval across projects.
