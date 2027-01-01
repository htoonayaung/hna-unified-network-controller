"""HNA-006C offline contract projection, NOT a live collector or planner input.

PR15 draft accepts a fixture lacking timestamp and explicit section status.
Preserve absence without treating it as confirmed empty, fresh or operational.
Only typed data fields are returned. Raw error text and command maps are omitted.
Typed device values may still be sensitive; this is not a public export or secret scanner.
"""
from datetime import datetime, timezone
from typing import Annotated, Any, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, model_validator

Vendor = Literal['cisco_ios','huawei_vrp','h3c_comware','zte','mikrotik']
Status = Literal['ok','partial','unreachable','auth_failed','timeout','parse_error','unsupported','stale']
Identifier = StrictStr

class Model(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)

class Device(Model):
    device_id: Identifier
    hostname: StrictStr
    loopback: StrictStr | None = None
    mgmt_ip: StrictStr | None = None
    model: StrictStr | None = None
    os_version: StrictStr | None = None
    role: Literal['PE','P','CE','unknown']
    vendor: Vendor

Mbps = Annotated[StrictInt | float, Field(ge=0, le=9_223_372_036_854, allow_inf_nan=False)]
Nonnegative = Annotated[StrictInt, Field(ge=0, le=2**31-1)]
UInt32 = Annotated[StrictInt, Field(ge=0, le=2**32-1)]
Priority = Annotated[StrictInt, Field(ge=0, le=7)]

class Interface(Model):
    device_id: Identifier
    name: StrictStr
    admin_up: StrictBool
    oper_up: StrictBool
    bandwidth_mbps: Mbps | None = None
    description: StrictStr | None = None
    ipv4: StrictStr | None = None
    mtu: Nonnegative | None = None
    ospf_cost: Nonnegative | None = None
    te_metric: Nonnegative | None = None
    reservable_mbps: Mbps | None = None
    reserved_mbps: Mbps | None = None

    @model_validator(mode='after')
    def bandwidth_bounds(self):
        if self.reservable_mbps is not None and self.bandwidth_mbps is not None and self.reservable_mbps > self.bandwidth_mbps:
            raise ValueError('reservable bandwidth exceeds interface bandwidth')
        if self.reserved_mbps is not None and self.reservable_mbps is not None and self.reserved_mbps > self.reservable_mbps:
            raise ValueError('reserved bandwidth exceeds reservable bandwidth')
        return self

class Neighbor(Model):
    cost: Nonnegative
    interface: StrictStr
    neighbor_id: Identifier
    state: StrictStr

class Ospf(Model):
    device_id: Identifier
    areas: list[StrictStr]
    neighbors: list[Neighbor]
    router_id: StrictStr

class RsvpSession(Model):
    dst: StrictStr
    src: StrictStr
    state: Literal['up','down']
    tunnel_id: Nonnegative

class Rsvp(Model):
    device_id: Identifier
    neighbors: list[StrictStr]
    sessions: list[RsvpSession]

class TedLink(Model):
    affinity: UInt32 | None = None
    dst: Identifier
    interface: StrictStr
    metric: Nonnegative
    provenance: Literal['headend','synthetic']
    reservable_mbps: Mbps
    src: Identifier
    srlg: list[UInt32]
    stale: StrictBool
    unreserved_mbps_by_priority: Annotated[list[Mbps], Field(min_length=8,max_length=8)]

    @model_validator(mode='after')
    def bandwidth_bounds(self):
        if self.src == self.dst or any(x > self.reservable_mbps for x in self.unreserved_mbps_by_priority):
            raise ValueError('invalid TED direction or bandwidth')
        return self

class Hop(Model):
    hop: StrictStr
    resolution: Literal['resolved','unresolved']

class Tunnel(Model):
    affinity_exclude: UInt32 | None = None
    affinity_include: UInt32 | None = None
    bandwidth_mbps: Mbps
    device_id: Identifier
    dst: StrictStr
    explicit_path: list[StrictStr]
    hold_priority: Priority
    name: StrictStr
    path_option: Literal['dynamic','explicit']
    resolved_hops: list[Hop]
    setup_priority: Priority
    src: StrictStr
    state: Literal['up','down']
    tunnel_id: Nonnegative

class Capability(Model):
    ospf: StrictBool
    ted: StrictBool
    rsvp_te: StrictBool
    mpls_te: StrictBool
    affinity: StrictBool
    srlg: StrictBool
    commands: dict[StrictStr, StrictStr] | None = None

class Data(Model):
    device: Device | None = None
    interfaces: list[Interface] | None = None
    ospf: Ospf | None = None
    ted_link: list[TedLink] | None = None
    rsvp: Rsvp | None = None
    tunnels: list[Tunnel] | None = None

class Envelope(Model):
    schema_version: Literal['1.0']
    vendor: Vendor
    device_id: Identifier
    collected_at: StrictStr | None = None
    status: Status
    capability: Capability
    data: Data
    errors: list[Any]

    @model_validator(mode='after')
    def consistency(self):
        d = self.data
        owned = [d.device, d.ospf, d.rsvp, *(d.interfaces or []), *(d.tunnels or [])]
        if any(row is not None and row.device_id != self.device_id for row in owned):
            raise ValueError('device identity mismatch')
        if d.device is not None and d.device.vendor != self.vendor:
            raise ValueError('vendor identity mismatch')
        for rows, key in ((d.interfaces or [], lambda r:r.name), (d.tunnels or [],lambda r:r.tunnel_id)):
            if len({key(row) for row in rows}) != len(rows):
                raise ValueError('duplicate device-local identity')
        if self.status == 'ok' and self.errors:
            raise ValueError('ok collection cannot contain errors')
        return self

def _timestamp(value):
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z','+00:00'))
        if parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise ValueError('timezone-aware collected_at required when provided') from None

def project_fixture(payload: dict, *, expected_device_id: str, device_uuid: UUID) -> dict:
    """Pure in-memory fixture preview. Caller supplies trusted inventory mapping.

    Never returns a planner Snapshot; even complete-looking fixtures are not live.
    Never persist or execute commands from a vendor envelope. No API route here.
    """
    if not isinstance(device_uuid, UUID) or not expected_device_id:
        raise ValueError('trusted inventory identity required')
    e = Envelope.model_validate(payload)
    if e.device_id != expected_device_id:
        raise ValueError('unexpected inventory device')
    timestamp = _timestamp(e.collected_at)
    sections = {}
    for name in ('device','interfaces','ospf','ted_link','rsvp','tunnels'):
        value = getattr(e.data,name)
        if value is None:
            state = 'NOT_OBSERVED'
        elif isinstance(value,list) and not value:
            state = 'EMPTY_UNVERIFIED'
        else:
            state = 'FIXTURE_DATA'
        if e.status != 'ok':
            state = 'UNVERIFIED_COLLECTION'
        if isinstance(value,list):
            records = [r.model_dump(mode='json') for r in value]
        elif value is not None:
            records = value.model_dump(mode='json')
        else:
            records = None
        sections[name] = {'status':state,'data':records}
    return {'mode':'SYNTHETIC','operational':False,'router_access':False,
            'planner_eligible':False,'id':str(device_uuid),'device_id':e.device_id,
            'vendor':e.vendor,'collection_status':e.status,'collected_at':timestamp,
            'freshness':'UNVERIFIED','empty_tables_confirmed':False,'sections':sections,
            'capabilities':e.capability.model_dump(mode='json',exclude={'commands'}),
            'error_count':len(e.errors)}
