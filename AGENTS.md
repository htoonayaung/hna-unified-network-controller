# AGENTS.md — HNA Unified Network Controller

## Roles
- Owner / Final Approval: Htoo
- Lead Architect + Core Development + Integration: ChatGPT
- Muse 01 Platform Engineer (open-source research): Luna
- Muse 02 QA Engineer (testing & security review): Nora

## Rules for all AI
1. One master blueprint, one source tree, one roadmap. No parallel rewrites.
2. Work on independent branches; open pull requests. Never edit `main` directly.
3. No merge before independent review + tests pass; final merge/deployment only after Htoo approves.
4. No production access. No passwords, SSH private keys, API tokens, production configs or public IPs in repo/chat/third-party AI.
5. Read-only by default; writes only preview -> approval (hash-bound, expiry) -> verify -> rollback.
6. Evidence over opinion: test results and actual router behavior decide disputes.
7. Every phase ends with an independent review report in `reviews/`.
8. Vendor support claimed only per exact platform/image tested.
