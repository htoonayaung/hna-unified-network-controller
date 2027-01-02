"""MVP synthetic read-only application. No DB connection, live transport or job handler."""
from pathlib import Path
from uuid import UUID
from typing import Annotated
from secrets import compare_digest
import re
import os
from fastapi import FastAPI, Depends, Header, HTTPException, Request as HTTPRequest
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from .domain import DomainError, Request, utcnow
from .planner import compute
from .qualification_read_model import qualification_observation
from .mvp_fixture import devices, snapshot, state, REVISION

WEB=Path(__file__).with_name("mvp_web")
TOKEN_RE=re.compile(r"[A-Za-z0-9_-]{32,128}\Z")

def build_mvp(*, token: str|None=None, live_snapshot_path: str|None=None, trust_registry=None, qualification_path: Path|None=None, observation_store=None):
    """Explicit local-only access token; no token means all data endpoints denied."""
    if token is not None and not TOKEN_RE.fullmatch(token):
        raise ValueError("HNA_MVP_TOKEN must contain 32–128 URL-safe characters")
    app=FastAPI(title="HNA offline MVP",docs_url=None,redoc_url=None,openapi_url=None)

    @app.middleware("http")
    async def security_headers(request,call_next):
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["Content-Security-Policy"]="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        return response

    @app.exception_handler(DomainError)
    async def domain_handler(request: HTTPRequest,exc: DomainError):
        return JSONResponse(status_code=exc.status,content={"code":exc.code,"message":exc.detail})

    @app.exception_handler(RequestValidationError)
    async def input_handler(request: HTTPRequest,exc: RequestValidationError):
        return JSONResponse(status_code=422,content={"code":"INVALID_INPUT","message":"Invalid request fields or constraints."})

    def authorize(authorization:Annotated[str|None,Header()]=None):
        if token is None:
            raise HTTPException(status_code=503,detail="Offline access token not configured")
        candidate=authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
        if not TOKEN_RE.fullmatch(candidate) or not compare_digest(candidate,token):
            raise HTTPException(status_code=401,detail="Valid offline access token required")
        return True

    @app.get("/health")
    def health():
        return {"mode":"OFFLINE_MVP","operational":False,"auth_configured":token is not None,
                "database_connected":observation_store is not None,"router_access":False}

    @app.get("/",include_in_schema=False)
    def index():
        return FileResponse(WEB/"index.html",media_type="text/html")

    @app.get("/assets/main.css",include_in_schema=False)
    def css():
        return FileResponse(WEB/"main.css",media_type="text/css")

    @app.get("/assets/main.js",include_in_schema=False)
    def js():
        return FileResponse(WEB/"main.js",media_type="application/javascript")

    @app.get("/api/v1/mvp/state",dependencies=[Depends(authorize)])
    def read_state():
        return state()

    @app.get("/api/v1/mvp/devices/{device_id}",dependencies=[Depends(authorize)])
    def device(device_id:UUID):
        info=next((d for d in devices() if d["id"]==str(device_id)),None)
        if info is None: raise HTTPException(status_code=404,detail="Unknown fixture device")
        payload=state()
        links=[e for e in payload["snapshot"]["links"] if e["src"]==str(device_id)]
        tunnels=[t for t in payload["tunnels"] if t["headend"]==str(device_id) or t["tailend"]==str(device_id)]
        return {"mode":"SYNTHETIC","device":info,"outgoing_links":links,"tunnels":tunnels}

    def _latest_state():
        if observation_store is not None:
            return observation_store.latest_state()
        from .live_state import live_state
        return live_state(live_snapshot_path)

    @app.get("/api/v1/live/state",dependencies=[Depends(authorize)])
    def live_read_state():
        return _latest_state()

    @app.get("/api/v1/observations/latest",dependencies=[Depends(authorize)])
    def observations_latest():
        return _latest_state()

    @app.get("/api/v1/observations/topology",dependencies=[Depends(authorize)])
    def observations_topology():
        st=_latest_state()
        return {"mode":st["mode"],"source":st.get("source"),"collected_at":st.get("collected_at"),
                "age_s":st.get("age_s"),"devices":st["devices"],"links":st["links"]}

    @app.get("/api/v1/observations/links",dependencies=[Depends(authorize)])
    def observations_links():
        st=_latest_state()
        return {"mode":st["mode"],"links":st["links"]}

    @app.get("/api/v1/observations/tunnels",dependencies=[Depends(authorize)])
    def observations_tunnels():
        st=_latest_state()
        return {"mode":st["mode"],"tunnels":st["tunnels"]}

    @app.get("/api/v1/live/devices/{device_id}",dependencies=[Depends(authorize)])
    def live_device(device_id:str):
        from .live_state import live_state
        st=_latest_state()
        info=next((d for d in st["devices"] if d["id"]==device_id),None)
        if info is None: raise HTTPException(status_code=404,detail="Unknown live device")
        return {"mode":st["mode"],"device":info,
                "outgoing_links":[e for e in st["links"] if e["src"]==device_id],
                "tunnels":[t for t in st["tunnels"] if t["headend"]==device_id]}

    @app.post("/api/v1/live/preview",dependencies=[Depends(authorize)])
    def live_preview(body:dict):
        from .live_state import live_cspf_preview, live_cspf_preview_from_snapshot
        if observation_store is not None:
            return live_cspf_preview_from_snapshot(observation_store.latest_snapshot(), trust_registry,
                src=str(body.get("src","")), dst=str(body.get("dst","")),
                bandwidth_bps=int(body.get("bandwidth_bps",0)))
        return live_cspf_preview(live_snapshot_path, trust_registry,
            src=str(body.get("src","")), dst=str(body.get("dst","")),
            bandwidth_bps=int(body.get("bandwidth_bps",0)))

    @app.get("/api/v1/qualification/observations", dependencies=[Depends(authorize)])
    def read_qualification():
        return qualification_observation(qualification_path)


    @app.post("/api/v1/mvp/preview",dependencies=[Depends(authorize)])
    def preview(body:Request):
        now=utcnow()
        snap=snapshot(now)
        result=compute(snap,body,now)
        return {"mode":"SYNTHETIC","revision":REVISION,"operational":False,
                "request":body,"result":result}
    return app

def from_environment():
    registry=None
    reg_path=os.environ.get("HNA_TRUST_REGISTRY")
    if reg_path:
        from .trust_gate import load_registry
        registry=load_registry(reg_path)
    evidence_path = os.environ.get("HNA_QUALIFICATION_EVIDENCE")
    store = None
    if os.environ.get("HNA_LIVE_PERSISTENCE") == "true":
        from .persistence.live_observations import LiveObservationStore
        store = LiveObservationStore.from_url(os.environ["HNA_DATABASE_URL"])
    return build_mvp(token=os.environ.get("HNA_MVP_TOKEN") or None,
        live_snapshot_path=os.environ.get("HNA_LIVE_SNAPSHOT") or None,
        trust_registry=registry,
        qualification_path=Path(evidence_path) if evidence_path else None,
        observation_store=store)
