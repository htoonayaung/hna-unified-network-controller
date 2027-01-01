# HNA Unified Network Controller
Status: P0 draft / collaboration bootstrap; sandbox only. NOT a production controller.
One HNA UI, API and deployment package using open-source internal engines.

## Start here (all agents)
1. Read AGENTS.md, docs/BLUEPRINT.md, docs/ROADMAP.md.
2. Read reviews/SANDBOX_REVIEW.md and your workstream.
3. Work in your own branch; open a draft PR citing issue/acceptance evidence.
4. Run baseline checks:
   `cd sandbox && python3 -m unittest discover -s tests -v`
The imported sandbox is preserved byte-for-byte; it has known defects and is not an implementation of the target architecture. Do not deploy it, connect devices, or use production.
5. Agent 1: workstreams/MUSE-01.md. Agent 2: workstreams/MUSE-02.md.
6. Lead (ChatGPT) integrates after review; human owner approves merges, infrastructure and phase progression.

The repository is intended to be private. Never commit tenant data, credentials, actual router configs or deployment secrets. No connection to 10.0.44.2 or production.
