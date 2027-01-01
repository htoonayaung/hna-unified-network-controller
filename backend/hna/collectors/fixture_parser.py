"""Strict parser for synthetic IOS-style fixtures only, not vendor certification."""
import re
from ipaddress import IPv4Address
from pydantic import ValidationError
from .contracts import FixtureResponse, Observation, Platform, TunnelRow, TedRow, Device

PLATFORM = Platform(vendor="Cisco",os="IOS",version="fixture-v1",image="synthetic")
VERSION = "ios-synthetic-v1"
HEADER = re.compile(r"Headend\s+Tunnel\s+Tailend\s+State(?:\s+Setup\s+Hold\s+Bandwidth\(kbps\))?",re.I)
TUNNEL = re.compile(r"([A-Za-z0-9_.:-]+)\s+(Tunnel[0-9]+)\s+([A-Za-z0-9_.:-]+)\s+(up|down)\s+([0-7])\s+([0-7])\s+([0-9]{1,16})",re.I)
TED = re.compile(r"Router ID:\s*(\S+)\s+Link ID:\s*(\S+)\s+Metric:\s*(\d{1,10})\s+Reservable:\s*(\d{1,16})\s*kbps",re.I)

def collect(device: Device, response: FixtureResponse) -> Observation:
    if (device.id,device.environment)!=(response.device,response.environment):
        raise ValueError("fixture scope mismatch")
    base=dict(device=device.id,environment=device.environment,command=response.command,
              observed_at=response.observed_at,transport=response.transport,parser_version=VERSION)
    def result(status,**rows):
        return Observation(**base,parse_status=status,**rows)
    if response.transport!="FIXTURE_OK":
        return result("NOT_RUN")
    if device.platform!=PLATFORM:
        return result("UNSUPPORTED")
    if not response.complete:
        return result("TRUNCATED")
    lines=[s.strip() for s in response.text.splitlines() if s.strip()]
    if not lines:
        return result("PARSE_ERROR")
    try:
        if response.command=="tunnels_brief":
            if lines[0].casefold()=="mpls traffic-eng tunnels brief":
                lines=lines[1:]
            if not lines or not HEADER.fullmatch(lines[0]):
                return result("PARSE_ERROR")
            rows=lines[1:]
            if rows==["(no head-end tunnels on this transit router)"] or not rows:
                return result("EMPTY_CONFIRMED")
            tunnels=[]
            identities=set()
            for line in rows:
                m=TUNNEL.fullmatch(line)
                if m is None:
                    return result("PARSE_ERROR")
                h,name,t,state,setup,hold,bw=m.groups()
                key=(h,name.casefold())
                if key in identities:
                    return result("PARSE_ERROR")
                identities.add(key)
                tunnels.append(TunnelRow(headend=h,name=name,tailend=t,state=state.lower(),
                    setup_priority=int(setup),holding_priority=int(hold),requested_bps=int(bw)*1000))
            return result("OK",tunnels=tuple(tunnels))
        if lines[0].casefold()!="ospf traffic-eng topology":
            return result("PARSE_ERROR")
        if len(lines)==1:
            # Header alone is not affirmative proof of an empty TED.
            return result("PARSE_ERROR")
        ted=[]
        for line in lines[1:]:
            m=TED.fullmatch(line)
            if m is None:
                return result("PARSE_ERROR")
            router,link,metric,bw=m.groups()
            ted.append(TedRow(router_id=str(IPv4Address(router)),link_id=str(IPv4Address(link)),
                              metric=int(metric),reservable_bps=int(bw)*1000))
        return result("OK",ted=tuple(ted))
    except (ValueError,ValidationError):
        return result("PARSE_ERROR")
