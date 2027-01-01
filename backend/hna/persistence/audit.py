"""Versioned audit chain; independent trusted checkpoint supplied by caller.
No anchor storage or signatures are claimed by this module.
"""
from datetime import datetime
from typing import Literal, Iterable
from uuid import UUID
from pydantic import Field, StrictInt, model_validator
from ..domain import Immutable, digest

ZERO="0"*64
HASH=r"^[0-9a-f]{64}$"

class EventBody(Immutable):
    environment: UUID
    sequence: StrictInt = Field(ge=1,le=2**63-1)
    actor: UUID
    action: Literal["POLL_RECORDED","SNAPSHOT_RECORDED","PLAN_CREATED","MOCK_APPROVAL","DENIED"]
    outcome: Literal["OK","DENIED","ERROR"]
    subject: UUID
    subject_digest: str = Field(pattern=HASH)
    observed_at: datetime
    previous_hash: str = Field(pattern=HASH)
    schema_version: Literal[1] = 1
    @model_validator(mode="after")
    def check(self):
        if self.observed_at.utcoffset() is None:
            raise ValueError("timezone required")
        return self

class Event(Immutable):
    body: EventBody
    event_hash: str = Field(pattern=HASH)

class Anchor(Immutable):
    environment: UUID
    count: StrictInt = Field(ge=0,le=2**63-1)
    tail_hash: str = Field(pattern=HASH)
    schema_version: Literal[1] = 1

def make_event(body: EventBody) -> Event:
    return Event(body=body,event_hash=digest(body))

def verify(events: Iterable[Event], anchor: Anchor | None) -> bool:
    """Exact checkpoint verification: missing, stale, tampered or truncated fails.
    Anchor must be retrieved from a separately protected authority by caller.
    """
    if anchor is None:
        return False
    count,previous=0,ZERO
    for event in events:
        count+=1
        body=event.body
        if (body.environment!=anchor.environment or body.sequence!=count or
            body.previous_hash!=previous or digest(body)!=event.event_hash):
            return False
        previous=event.event_hash
    return count==anchor.count and previous==anchor.tail_hash
