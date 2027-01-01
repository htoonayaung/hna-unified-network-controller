# HNA offline platform
Start: cp .env.example .env (set values), docker compose up --build -d
Migrate: docker compose exec api alembic upgrade head
Health: curl http://127.0.0.1:8080/health
Stop: docker compose down (add -v only to delete disposable DB volume)
Only gateway publishes 127.0.0.1 port. Worker operational jobs disabled.
No router access, polling, or production connectivity.
