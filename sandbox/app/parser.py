import re
class ParseResult:
    def __init__(self,status,items=None,error=None,raw=""):
        self.status=status; self.items=items or []; self.error=error; self.raw=raw
    def to_dict(self): return {"status":self.status,"items":self.items,"error":self.error}
# status: ok | empty | error  (empty != error != ssh failure)
def parse_tunnels_brief(text):
    if text is None or not text.strip(): return ParseResult("error",error="empty output / no response",raw=text or "")
    if "%" in text and ("Invalid" in text or "Ambiguous" in text or "Incomplete" in text):
        return ParseResult("error",error=text.strip().splitlines()[0],raw=text)
    items=[]
    for line in text.splitlines():
        m=re.search(r'(\S+)\s+(Tunnel\d+)\s+(\S+)\s+(up|down)\s+(\d+)\s+(\d+)\s+(\d+)',line,re.I)
        if m:
            items.append({"name":m.group(2),"headend":m.group(1),"tailend":m.group(3),"state":m.group(4).lower(),
                          "setup_priority":int(m.group(5)),"holding_priority":int(m.group(6)),"requested_kbps":int(m.group(7)),
                          "requested_bps":int(m.group(7))*1000,"raw":line.strip()})
    if not items:
        # header present but no tunnels = transit node / empty table, not failure
        if "tunnel" in text.lower() or "head" in text.lower(): return ParseResult("empty",raw=text)
        return ParseResult("error",error="unrecognized output (R3/R6-style parse failure)",raw=text)
    return ParseResult("ok",items,raw=text)
def parse_ospf_te_topology(text):
    if not text or not text.strip(): return ParseResult("error",error="empty output",raw=text or "")
    if "% Invalid" in text: return ParseResult("error",error="invalid command",raw=text)
    items=[]
    for line in text.splitlines():
        m=re.search(r'Router ID:\s*(\S+).*?Link ID:\s*(\S+).*?Metric:\s*(\d+).*?Reservable:\s*(\d+)\s*kbps',line,re.I)
        if m: items.append({"router_id":m.group(1),"link_id":m.group(2),"te_metric":int(m.group(3)),
                            "reservable_bps":int(m.group(4))*1000,"raw":line.strip(),
                            "resolution_status":"unresolved","resolution_method":"ted-only"})
    if not items:
        if "traffic-eng" in text.lower() or "topology" in text.lower(): return ParseResult("empty",raw=text)
        return ParseResult("error",error="unrecognized TE topology output",raw=text)
    return ParseResult("ok",items,raw=text)
ALLOWLIST={"show version","show ip interface brief","show ip ospf neighbor","show ospf traffic-eng topology",
"show mpls traffic-eng tunnels brief","show mpls traffic-eng tunnels","show ip rsvp interface","show mpls forwarding-table"}
def check_allowlist(cmd): return cmd.strip().lower() in ALLOWLIST
