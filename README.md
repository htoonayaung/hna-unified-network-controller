# HNA Unified Network Controller

Multi-vendor network automation and MPLS-TE controller. Read-only first; no production access.

- Blueprint: `docs/BLUEPRINT.md`
- Roadmap: `docs/ROADMAP.md`
- Agent rules/roles: `AGENTS.md`
- Sandbox prototype (mock data only): `sandbox/`

Run sandbox tests:
```bash
cd sandbox && python3 -m unittest discover -s tests -v
python3 -m app.server  # http://127.0.0.1:8080
```
