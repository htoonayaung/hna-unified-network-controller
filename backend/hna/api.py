"""ASGI test factory only: injected synthetic state, bearer sessions, no login/write transport."""
from uuid import UUID
from threading import RLock
from datetime import datetime
from fastapi import FastAPI, Depends, Header, Request as HTTPRequest
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from .domain import Immutable, Request, DomainError, digest, utcnow
from .workflow import create_plan, approve
from .planner import compute

class Approve(Immutable):
    plan_digest: str

def build_test_app(*, snapshot, sessions, fingerprints, backups, clock=utcnow):
    """No default session, no production configuration, no global ASGI app.
    sessions: server-injected mapping bearer token -> (Actor, expiry).
    All state is synthetic/in-memory; test harness only.
    """
    if not sessions or snapshot.provenance!="synthetic":
        raise ValueError("explicit mock sessions and synthetic snapshot required")
    app=FastAPI(title="HNA offline contract",docs_url=None,redoc_url=None,openapi_url=None)
    plans, approvals, lock = {}, {}, RLock()

    @app.exception_handler(DomainError)
    async def handle_domain(request: HTTPRequest, exc: DomainError):
        return JSONResponse(status_code=exc.status,content={"code":exc.code,"message":exc.detail})

    @app.exception_handler(RequestValidationError)
    async def handle_input(request: HTTPRequest, exc: RequestValidationError):
        return JSONResponse(status_code=422,content={"code":"INVALID_INPUT","message":"invalid request fields"})

    def actor(authorization: str|None=Header(default=None)):
        token = authorization[7:] if authorization and authorization.startswith("Bearer ") else None
        session=sessions.get(token) if token else None
        if session is None or session[1]<=clock():
            raise DomainError("UNAUTHENTICATED","valid mock session required",401)
        if session[0].environment!=snapshot.environment:
            raise DomainError("FORBIDDEN","scope mismatch",403)
        return session[0]

    @app.get("/health")
    def health():
        return {"mode":"OFFLINE_TEST","operational":False}

    @app.post("/api/v1/plans")
    def plan(body:Request, who=Depends(actor)):
        with lock:
            if who.role!="requester":
                raise DomainError("FORBIDDEN","requester role required",403)
            now=clock()
            result=compute(snapshot,body,now)
            fp=fingerprints.get(body.src)
            if not fp:
                raise DomainError("EVIDENCE_MISSING","headend fingerprint unavailable")
            p=create_plan(who,snapshot,body,result,fp,now)
            plans[p.id]=p
            return {"plan":p,"plan_digest":digest(p)}

    @app.post("/api/v1/changes/{pid}/approve")
    def approval(pid:UUID,body:Approve,who=Depends(actor)):
        with lock:
            p=plans.get(pid)
            if p is None:
                raise DomainError("NOT_FOUND","plan not found",404)
            if pid in approvals:
                raise DomainError("ALREADY_APPROVED","approval already recorded")
            a=approve(actor=who,plan=p,expected_digest=body.plan_digest,snapshot=snapshot,
                fingerprint=fingerprints.get(p.request.src),backup=backups.get(p.request.src),
                recompute=compute,now=clock())
            approvals[pid]=a
            return a
    return app
