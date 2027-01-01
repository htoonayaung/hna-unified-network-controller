from dataclasses import dataclass, field, asdict
from typing import Optional

@dataclass
class Device:
    id: str; name: str; vendor: str="Cisco"; model: str="mock"; image: str="mock-ios"
    router_id: str=""; mgmt: str=""; environment: str="sandbox"
    capabilities: dict = field(default_factory=lambda:{"te":True,"pcep":False})
    ssh_status: str="unknown"; parser_status: str="unknown"; last_poll: Optional[str]=None
    provenance: str="mock"

@dataclass
class DirectedLink:
    id: str; physical_link_id: str; local_device: str; remote_device: str
    local_interface: str; remote_interface: str; local_address: str=""; remote_address: str=""
    te_metric: int=10; reservable_bps: int=100_000_000
    unreserved_bps: list = field(default_factory=lambda:[100_000_000]*8)  # priority 0..7
    admin_groups: int=0; srlg: Optional[list]=None  # None = unknown/unverified
    state: str="up"; source: str="mock"; timestamp: str=""; parse_quality: str="ok"
    resolution_status: str="resolved"; resolution_method: str="mock-inventory"
    raw: dict = field(default_factory=dict)

@dataclass
class Tunnel:
    id: str; headend: str; tailend: str; name: str=""; state: str="up"
    setup_priority: int=7; holding_priority: int=7; requested_bps: int=0
    path_option: str="dynamic"; ero: list=field(default_factory=list); rro: list=field(default_factory=list)
    source: str="mock"; timestamp: str=""

def to_dict(x): return asdict(x)
