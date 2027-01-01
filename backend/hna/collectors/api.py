"""Mountable read-only fixture router. No transport, login or global application."""
from typing import Callable
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from .contracts import Observation
from ..workflow import Actor

def fixture_router(*, authenticated_actor:Callable, observations:tuple[Observation,...]):
    if not callable(authenticated_actor) or any(o.provenance!="synthetic" for o in observations):
        raise ValueError("explicit auth dependency and synthetic observations required")
    router=APIRouter(prefix="/api/v1/observations",tags=["offline observations"])
    @router.get("")
    def list_observations(device:UUID|None=None,actor:Actor=Depends(authenticated_actor)):
        if not isinstance(actor,Actor):
            raise HTTPException(status_code=401,detail="valid scoped fixture actor required")
        result=[item for item in observations if item.environment==actor.environment and
                (device is None or item.device==device)]
        return {"mode":"OFFLINE_TEST","observations":result}
    return router
