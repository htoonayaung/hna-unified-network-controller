# HNA Controller — Sandbox Prototype
Mock-data only. Touches **no** lab, production, or network device. Pure Python 3 stdlib (no pip installs needed).

## Run
```bash
cd hna-controller-sandbox
python3 -m app.server          # http://127.0.0.1:8080
```
Open the URL: topology (click routers), tunnels, devices, CSPF planner what-if.
Try planner: PE1 → PE2, 20 Mbps → path via P2 (avoids 10 Mbps P1). 200 Mbps → infeasible.

Optional auth: `HNA_TOKEN=choose-a-token python3 -m app.server` then POST /api/v1/login {"token":"..."} → use X-Session header. Session 30 min, login rate-limit 5/min.

## Test
```bash
python3 -m unittest discover -s tests -v
```

## API (dry-run only)
GET /api/v1/health · /devices · /topology · /tunnels · /audit
POST /api/v1/plans {src,dst,bandwidth_bps,priority,waypoints,exclude,affinity_mask} → plan + plan_hash
POST /api/v1/plans/{hash}/approve {approver}

## Docker (optional)
```bash
cp .env.example .env   # set HNA_TOKEN
docker compose up --build
```

## Layout
app/ models·topology·cspf·parser·workflow·server · frontend/index.html · fixtures/ parser cases · tests/ · BLUEPRINT-v0.2.md
