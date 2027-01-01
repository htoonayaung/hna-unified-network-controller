"""Offline platform entrypoint. Operational API factory is Lead-owned;
until provided this serves health only, no router access, no polling."""
import os
from fastapi import FastAPI
app = FastAPI(title="HNA offline platform", docs_url=None, redoc_url=None, openapi_url=None)
@app.get("/health")
def health():
    return {"mode": "OFFLINE_PLATFORM", "operational": False,
            "database_configured": bool(os.environ.get("HNA_DATABASE_URL"))}
