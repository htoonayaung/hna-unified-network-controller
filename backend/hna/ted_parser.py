"""Directional Cisco OSPF TE database parser (HNA-007C1).
Parses `show mpls traffic-eng topology`. Never infers missing bandwidth,
direction, or physical identity: unknown = None, unresolved labelled."""
import re
NODE=re.compile(r'IGP Id:\s*([\d.]+),\s*MPLS TE Id:\s*([\d.]+)')
LINK=re.compile(r'link\[(\d+)\]:\s*([^,]+),\s*Nbr IGP Id:\s*([\d.]+)')
INTF=re.compile(r'Intf Address:\s*([\d.]+),\s*Nbr Intf Address:\s*([\d.]+)')
METRIC=re.compile(r'TE metric:\s*(\d+),\s*IGP metric:\s*(\d+)')
BW=re.compile(r'physical_bw:\s*(\d+)\s*\(kbps\),\s*max_reservable_bw_global:\s*(\d+)\s*\(kbps\)')
BW_SUB=re.compile(r'max_reservable_bw_sub:\s*(\d+)\s*\(kbps\)')
POOL=re.compile(r'bw\[(\d)\]:\s*(\d+)\s+(\d+)\s+(\d+)')
SRLG=re.compile(r'SRLGs:\s*(.+)')
def parse_ted(text, *, observed_at=None, stale=False, provenance="live"):
    links=[]; cur_node=None; cur=None
    def flush():
        if cur: links.append(cur)
    for line in text.splitlines():
        m=NODE.search(line)
        if m:
            flush(); cur=None; cur_node={"igp_id":m.group(1),"te_id":m.group(2)}; continue
        m=LINK.search(line)
        if m and cur_node:
            flush()
            cur={"src_router_id":cur_node["igp_id"],"src_te_id":cur_node["te_id"],
                 "dst_router_id":m.group(3),"link_index":int(m.group(1)),
                 "link_type":m.group(2).strip(),"local_intf_addr":None,"nbr_intf_addr":None,
                 "te_metric":None,"igp_metric":None,"physical_bw_kbps":None,
                 "max_reservable_bw_global_kbps":None,"max_reservable_bw_sub_kbps":None,
                 "unreserved_bw_global_kbps":[None]*8,"allocated_bw_kbps":[None]*8,
                 "unreserved_bw_sub_kbps":[None]*8,"srlgs":None}
            continue
        if cur is None: continue
        m=INTF.search(line)
        if m: cur["local_intf_addr"],cur["nbr_intf_addr"]=m.groups(); continue
        m=METRIC.search(line)
        if m: cur["te_metric"],cur["igp_metric"]=int(m.group(1)),int(m.group(2)); continue
        m=BW.search(line)
        if m: cur["physical_bw_kbps"],cur["max_reservable_bw_global_kbps"]=int(m.group(1)),int(m.group(2)); continue
        m=BW_SUB.search(line)
        if m: cur["max_reservable_bw_sub_kbps"]=int(m.group(1)); continue
        m=POOL.search(line)
        if m:
            p=int(m.group(1)); cur["allocated_bw_kbps"][p]=int(m.group(2))
            cur["unreserved_bw_global_kbps"][p]=int(m.group(3)); cur["unreserved_bw_sub_kbps"][p]=int(m.group(4)); continue
        m=SRLG.search(line)
        if m: cur["srlgs"]=[] if m.group(1).strip()=="None" else [x.strip() for x in m.group(1).split(",")]
    flush()
    # identity / resolution — no inference
    keys={(l["src_router_id"],l["dst_router_id"],l["local_intf_addr"],l["nbr_intf_addr"]) for l in links}
    for l in links:
        resolved = bool(l["local_intf_addr"] and l["nbr_intf_addr"])
        reverse = (l["dst_router_id"],l["src_router_id"],l["nbr_intf_addr"],l["local_intf_addr"]) in keys if resolved else False
        l["directed_link_id"]=(f'{l["src_router_id"]}->{l["dst_router_id"]}:'
            f'{l["local_intf_addr"]}->{l["nbr_intf_addr"]}') if resolved else None
        l["physical_link_id"]=("phy:"+":".join(sorted([l["local_intf_addr"],l["nbr_intf_addr"]]))) if reverse else None
        l["resolution_status"]="resolved" if reverse else ("missing_reverse" if resolved else "unresolved_endpoint")
        l["unreserved_bw_global_bps"]=[v*1000 if v is not None else None for v in l["unreserved_bw_global_kbps"]]
        l["observed_at"]=observed_at; l["stale"]=stale; l["provenance"]=provenance
    return {"schema":"hna.ted/1.1","provenance":provenance,"observed_at":observed_at,
            "stale":stale,"nodes":sorted({l["src_router_id"] for l in links}),
            "directed_links":links}
