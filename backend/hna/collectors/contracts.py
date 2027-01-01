"""Fixture-only collection contract. No network transport or CLI execution."""
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID
from pydantic import Field, StrictInt, model_validator
from ..domain import Immutable

Command = Literal["tunnels_brief", "ospf_te_topology"]
Transport = Literal["FIXTURE_OK", "TIMEOUT", "ERROR"]
ParseStatus = Literal["OK", "EMPTY_CONFIRMED", "PARSE_ERROR", "TRUNCATED", "UNSUPPORTED", "NOT_RUN"]

class Platform(Immutable):
    vendor: str = Field(min_length=1,max_length=64)
    os: str = Field(min_length=1,max_length=64)
    version: str = Field(min_length=1,max_length=64)
    image: str = Field(min_length=1,max_length=128)

class Device(Immutable):
    id: UUID
    environment: UUID
    platform: Platform

class FixtureResponse(Immutable):
    device: UUID
    environment: UUID
    command: Command
    transport: Transport
    complete: bool
    text: str = Field(max_length=1_000_000)
    observed_at: datetime

    @model_validator(mode="after")
    def check(self):
        if self.observed_at.utcoffset() is None:
            raise ValueError("timezone required")
        return self

class TunnelRow(Immutable):
    headend: str = Field(max_length=128)
    name: str = Field(max_length=64)
    tailend: str = Field(max_length=128)
    state: Literal["up","down"]
    setup_priority: StrictInt = Field(ge=0,le=7)
    holding_priority: StrictInt = Field(ge=0,le=7)
    requested_bps: StrictInt = Field(ge=0,le=2**63-1)

class TedRow(Immutable):
    router_id: str
    link_id: str
    metric: StrictInt = Field(ge=0,le=2**31-1)
    reservable_bps: StrictInt = Field(ge=0,le=2**63-1)
    # TED fixture has no adjacency identity or priority capacities.
    resolution: Literal["unresolved"] = "unresolved"
    unreserved_bps: tuple[None,None,None,None,None,None,None,None] = (None,)*8

class Observation(Immutable):
    device: UUID
    environment: UUID
    command: Command
    observed_at: datetime
    transport: Transport
    parse_status: ParseStatus
    parser_version: str
    tunnels: tuple[TunnelRow,...] = ()
    ted: tuple[TedRow,...] = ()
    provenance: Literal["synthetic"] = "synthetic"

    @model_validator(mode="after")
    def check(self):
        if self.observed_at.utcoffset() is None:
            raise ValueError("timezone required")
        if self.transport != "FIXTURE_OK" and self.parse_status != "NOT_RUN":
            raise ValueError("transport failure cannot be parsed")
        if self.transport == "FIXTURE_OK" and self.parse_status == "NOT_RUN":
            raise ValueError("fixture parse result required")
        if self.parse_status == "OK":
            if self.command == "tunnels_brief" and (not self.tunnels or self.ted):
                raise ValueError("tunnel observations required")
            if self.command == "ospf_te_topology" and (not self.ted or self.tunnels):
                raise ValueError("TED observations required")
        elif self.tunnels or self.ted:
            raise ValueError("non-OK result cannot contain observations")
        return self

class Parser(Protocol):
    def parse(self, response: FixtureResponse) -> Observation: ...
