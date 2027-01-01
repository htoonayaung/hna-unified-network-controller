"""Cisco IOS read-only adapter. Offline parsers + allowlisted collector, disabled by default."""
import os, re
from datetime import datetime, timezone
ALLOW=("show ",)
DENY=("configure","reload","write","copy ","clear ","debug","terminal")
COMMANDS={"device":"show version","interfaces":"show ip interface brief","ospf":"show ip ospf neighbor","ted":"show mpls traffic-eng topology","rsvp":"show ip rsvp neighbor","tunnels":"show mpls traffic-eng tunnels brief"}
def is_allowed(cmd):
 c=cmd.strip().lower()
 return c.startswith(ALLOW) and not any(x in c for x in DENY) and ";" not in c and "|" not in c
def _sec(status,data=None,error=None):
 return {"status":status,"collected_at":datetime.now(timezone.utc).isoformat(),"data":data,"error":error}
def parse_device(raw,device_id="R1"):
 m=re.search(r"(\S+) uptime is",raw); v=re.search(r"Version ([\w.()]+)",raw); model=re.search(r"cisco (\S+)",raw,re.I)
 if not m: return _sec("parse_error",error="hostname not found")
 return _sec("ok",{"device_id":device_id,"hostname":m.group(1),"loopback":None,"mgmt_ip":None,"model":model.group(1) if model else None,"os_version":v.group(1) if v else None,"role":"unknown","vendor":"cisco_ios"})
def parse_interfaces(raw,device_id="R1"):
 rows=[]
 for line in raw.splitlines():
  m=re.match(r"(\S+)\s+(\S+)\s+YES\s+\S+\s+(up|down|administratively down)\s+(up|down)",line)
  if m: rows.append({"device_id":device_id,"name":m.group(1),"ipv4":None if m.group(2)=="unassigned" else m.group(2),"admin_up":m.group(3)=="up","oper_up":m.group(4)=="up","bandwidth_mbps":None,"mtu":None,"ospf_cost":None,"te_metric":None,"reservable_mbps":None,"reserved_mbps":None,"description":None})
 return _sec("ok" if rows else "parse_error",rows,None if rows else "no interfaces parsed")
def parse_ospf(raw,device_id="R1"):
 rows=[]
 for line in raw.splitlines():
  m=re.match(r"(\S+)\s+\d+\s+(\S+)/(\S+)\s+\S+\s+(\S+)",line)
  if m: rows.append({"neighbor_id":m.group(1),"state":m.group(2),"interface":m.group(4),"cost":0})
 return _sec("ok",{"device_id":device_id,"router_id":device_id,"areas":["0"],"neighbors":rows})
def parse_ted(raw,device_id="R1"):
 # Directional links; unknown bandwidth stays None, never zero. Stable ids.
 links=[]
 for m in re.finditer(r"(\S+)\s*->\s*(\S+)\s+iface=(\S+)\s+metric=(\d+)(?:\s+reservable=(\d+))?",raw):
  src,dst,iface,metric,res=m.groups()
  links.append({"link_id":f"{src}:{iface}->{dst}","physical_link_id":":".join(sorted([f"{src}:{iface}",dst])),"src":src,"dst":dst,"interface":iface,"metric":int(metric),"reservable_mbps":int(res) if res else None,"unreserved_mbps_by_priority":[None]*8,"affinity":None,"srlg":[],"provenance":"headend","stale":False})
 return _sec("ok" if links else "parse_error",links,None if links else "no TED links parsed")
def parse_rsvp(raw,device_id="R1"):
 neigh=re.findall(r"^(\d+\.\d+\.\d+\.\d+)\s",raw,re.M)
 return _sec("ok",{"device_id":device_id,"neighbors":neigh,"sessions":[]})
def parse_tunnels_brief(raw,device_id="R1"):
 tunnels=[]
 for m in re.finditer(r"Tunnel(\d+)\s+(\S+)\s+(\S+)\s+(\w+)",raw):
  tunnels.append({"device_id":device_id,"tunnel_id":int(m.group(1)),"name":f"Tunnel{m.group(1)}","src":m.group(2),"dst":m.group(3),"state":"up" if m.group(4).lower()=="up" else "down","bandwidth_mbps":None,"setup_priority":7,"hold_priority":7,"path_option":"dynamic","explicit_path":[],"resolved_hops":[]})
 ok=bool(tunnels) or "no tunnels" in raw.lower()
 return {"status":"ok" if ok else "parse_error","tunnels":tunnels}
PARSERS={"device":parse_device,"interfaces":parse_interfaces,"ospf":parse_ospf,"ted":parse_ted,"rsvp":parse_rsvp,"tunnels":lambda raw,device_id="R1": _sec(parse_tunnels_brief(raw,device_id)["status"],parse_tunnels_brief(raw,device_id)["tunnels"])}
class CiscoAdapter:
 vendor="cisco_ios"
 def capabilities(self,device=None): return {"ospf":True,"ted":True,"rsvp_te":True,"mpls_te":True,"affinity":True,"srlg":False,"commands":COMMANDS}
 def parse(self,section,raw,device=None): return PARSERS[section](raw,(device or {}).get("device_id","R1"))
 def collect(self,device,sections,transport=None):
  """R1-only pilot, disabled unless HNA_LIVE_PILOT=1 and device R1. transport(cmd)->raw injected; no polling here."""
  did=device.get("device_id")
  if os.environ.get("HNA_LIVE_PILOT")!="1" or did!="R1" or transport is None:
   return {"schema_version":"1.1","vendor":self.vendor,"device_id":did,"status":"unsupported","provenance":"synthetic","sections":{s:_sec("unsupported",error="live pilot disabled or not R1") for s in sections},"errors":[{"code":"PILOT_DISABLED"}]}
  out={}
  for s in sections:
   cmd=COMMANDS[s]
   assert is_allowed(cmd)
   try: out[s]=self.parse(s,transport(cmd),device)
   except Exception as e: out[s]=_sec("parse_error",error=type(e).__name__)
  status="ok" if all(v["status"]=="ok" for v in out.values()) else "partial"
  return {"schema_version":"1.1","vendor":self.vendor,"device_id":did,"collected_at":datetime.now(timezone.utc).isoformat(),"status":status,"provenance":"live","capability":self.capabilities(),"sections":out,"errors":[]}
