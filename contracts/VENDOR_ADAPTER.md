# HNA-006A Common Vendor Adapter Interface v1
Read-only only. No config commands. Live polling disabled until owner approves scope.
```python
from typing import Protocol
class VendorAdapter(Protocol):
    vendor: str  # cisco_ios|huawei_vrp|h3c_comware|zte|mikrotik
    def capabilities(self, device: dict) -> dict: ...
    def collect(self, device: dict, sections: list[str]) -> dict:
        """sections subset of devices,interfaces,ospf,ted,rsvp,tunnels.
        Returns normalized envelope (schemas.json). Never raises for device errors;
        returns error state. Raw output kept in raw_ref only, not inline secrets."""
    def parse(self, section: str, raw: str, device: dict) -> dict: ...
```
Envelope: {schema_version:"1.0", vendor, device_id, collected_at, status, capability, data:{...}, errors:[]}
Status/error: ok|partial|unreachable|auth_failed|timeout|parse_error|unsupported|stale
Capability: {ospf:bool,ted:bool,rsvp_te:bool,mpls_te:bool,affinity:bool,srlg:bool,commands:{section:read_only_cmd}}
Allowlist: show/display only; reject configure/reload/write.
