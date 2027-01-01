import re
ALLOW=("show ","display ")
def is_allowed(cmd): return cmd.strip().lower().startswith(ALLOW) and not any(x in cmd.lower() for x in ("configure","reload","write"))
def parse_tunnels_brief(raw,device_id="R1"):
    tunnels=[]
    for m in re.finditer(r"Tunnel(\d+)\s+(\S+)\s+(\S+)\s+(\w+)",raw):
        tunnels.append({"device_id":device_id,"tunnel_id":int(m.group(1)),"name":f"Tunnel{m.group(1)}","src":m.group(2),"dst":m.group(3),"state":"up" if m.group(4).lower()=="up" else "down","bandwidth_mbps":0,"setup_priority":7,"hold_priority":7,"path_option":"dynamic","explicit_path":[],"resolved_hops":[]})
    return {"status":"ok" if tunnels or "no tunnels" in raw.lower() else "parse_error","tunnels":tunnels}
