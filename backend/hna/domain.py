"""Strict, immutable offline planning contracts. No transport."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID
from hashlib import sha256
import json
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

class Immutable(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

class Request(Immutable):
    src: UUID
    dst: UUID
    bandwidth_bps: StrictInt = Field(gt=0)
    setup_priority: StrictInt = 7
    holding_priority: StrictInt = 7
    required_nodes: tuple[UUID, ...] = ()
    excluded_nodes: tuple[UUID, ...] = ()
    excluded_physical_link_ids: tuple[UUID, ...] = ()
    backup_mode: Literal["none", "link", "node"] = "none"

    @model_validator(mode="after")
    def check(self):
        if self.src == self.dst:
            raise ValueError("endpoints must differ")
        if self.setup_priority != 7 or self.holding_priority != 7:
            raise ValueError("only priority 7 supported; no preemption")
        for seq in (self.required_nodes, self.excluded_nodes, self.excluded_physical_link_ids):
            if len(seq) != len(set(seq)) or len(seq) > 100:
                raise ValueError("duplicate or too many constraints")
        if {self.src, self.dst} & (set(self.required_nodes) | set(self.excluded_nodes)):
            raise ValueError("endpoint in node constraints")
        if set(self.required_nodes) & set(self.excluded_nodes):
            raise ValueError("conflicting node constraints")
        return self

class Link(Immutable):
    id: UUID
    physical_id: UUID
    src: UUID
    dst: UUID
    metric: StrictInt = Field(ge=0)
    reservable_bps: StrictInt | None = Field(default=None, ge=0)
    unreserved_bps: tuple[StrictInt | None, ...] = Field(min_length=8,max_length=8)
    state: Literal["up","down","unknown"]
    quality: Literal["verified","stale","unresolved","conflict","unknown"]
    observed_at: datetime

    @model_validator(mode="after")
    def check(self):
        if self.src == self.dst or self.observed_at.utcoffset() is None:
            raise ValueError("invalid directed link")
        if any(b is not None and (b < 0 or (self.reservable_bps is not None and b > self.reservable_bps)) for b in self.unreserved_bps):
            raise ValueError("invalid unreserved bandwidth")
        return self

class Snapshot(Immutable):
    id: UUID
    environment: UUID
    observed_at: datetime
    nodes: tuple[UUID, ...]
    links: tuple[Link, ...]
    complete: bool
    provenance: Literal["synthetic"] = "synthetic"

    @model_validator(mode="after")
    def check(self):
        nodes = set(self.nodes)
        if self.observed_at.utcoffset() is None or len(nodes) != len(self.nodes):
            raise ValueError("invalid snapshot")
        if len({e.id for e in self.links}) != len(self.links):
            raise ValueError("duplicate edge")
        physical = {}
        for edge in self.links:
            if edge.src not in nodes or edge.dst not in nodes:
                raise ValueError("unknown link endpoint")
            pair = frozenset((edge.src,edge.dst))
            if physical.setdefault(edge.physical_id,pair) != pair:
                raise ValueError("conflicting physical link identity")
        return self

def digest(model: BaseModel) -> str:
    return sha256(json.dumps(model.model_dump(mode="json"),sort_keys=True,separators=(",",":")).encode()).hexdigest()

def fresh(at: datetime, now: datetime) -> bool:
    return 0 <= (now-at).total_seconds() <= 120

def utcnow():
    return datetime.now(timezone.utc)

class DomainError(Exception):
    def __init__(self, code, detail, status=409):
        self.code, self.detail, self.status = code, detail, status
        super().__init__(detail)

def validate_snapshot(snapshot: Snapshot, request: Request, now: datetime):
    if not set((request.src,request.dst,*request.required_nodes,*request.excluded_nodes)) <= set(snapshot.nodes):
        raise DomainError("UNKNOWN_NODE","node not in scoped snapshot",422)
    if not set(request.excluded_physical_link_ids) <= {e.physical_id for e in snapshot.links}:
        raise DomainError("UNKNOWN_LINK","excluded physical link unknown",422)
    if not snapshot.complete or not fresh(snapshot.observed_at,now):
        raise DomainError("STALE_SNAPSHOT","snapshot incomplete or stale")

def eligible(edge: Link, request: Request, now: datetime) -> bool:
    available = edge.unreserved_bps[7]
    return (edge.state == "up" and edge.quality == "verified"
            and fresh(edge.observed_at,now)
            and edge.reservable_bps is not None and available is not None
            and min(edge.reservable_bps,available) >= request.bandwidth_bps
            and edge.src not in request.excluded_nodes and edge.dst not in request.excluded_nodes
            and edge.physical_id not in request.excluded_physical_link_ids)

class Candidate(Immutable):
    nodes: tuple[UUID, ...]
    edge_ids: tuple[UUID, ...]
    metric: StrictInt

class Result(Immutable):
    status: Literal["FEASIBLE","NO_FEASIBLE_PATH","SEARCH_LIMIT"]
    primary: Candidate | None = None
    backup_status: Literal["NOT_REQUESTED","FEASIBLE","NO_FEASIBLE_PATH","SEARCH_LIMIT"] = "NOT_REQUESTED"
    backup: Candidate | None = None
