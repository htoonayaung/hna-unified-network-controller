import heapq
# CSPF priority policy: use unreserved_bps[setup_priority]; priority 7 = non-preemptive baseline.
# A tunnel may only preempt lower-importance (higher number) reservations if policy allows; sandbox: no preemption.
def compute_path(links, src, dst, bandwidth_bps=0, priority=7, waypoints=None, exclude=None,
                 affinity_mask=0, affinity_mode="exclude-any"):
    waypoints=waypoints or []; exclude=set(exclude or [])
    # ordered waypoints: chain segments
    points=[src]+waypoints+[dst]; full=[]; total=0
    for a,b in zip(points,points[1:]):
        seg=_dijkstra(links,a,b,bandwidth_bps,priority,exclude,affinity_mask,affinity_mode)
        if seg is None: return {"feasible":False,"reason":"infeasible: no path meeting bandwidth/priority/affinity/exclude constraints","path":[],"srlg":"unknown/unverified"}
        path,cost=seg; total+=cost
        full+= path[1:] if full else path
    return {"feasible":True,"path":full,"cost":total,"bandwidth_bps":bandwidth_bps,"priority":priority,
            "srlg":"unknown/unverified","note":"SRLG unknown — disjointness not guaranteed; preview only, not a reservation"}
def _dijkstra(links,src,dst,bw,prio,exclude,mask,mode):
    adj={}
    for l in links:
        if l.state!="up" or l.local_device in exclude or l.remote_device in exclude: continue
        if l.parse_quality!="ok": continue
        if bw and l.unreserved_bps[prio] < bw: continue
        if mask:
            if mode=="exclude-any" and (l.admin_groups & mask): continue
            if mode=="include-all" and (l.admin_groups & mask)!=mask: continue
            if mode=="include-any" and not (l.admin_groups & mask): continue
        adj.setdefault(l.local_device,[]).append((l.remote_device,l.te_metric))
    dist={src:0}; prev={}; pq=[(0,src)]
    while pq:
        d,u=heapq.heappop(pq)
        if d!=dist.get(u): continue
        if u==dst: break
        for v,w in adj.get(u,[]):
            nd=d+w
            if nd<dist.get(v,10**18): dist[v]=nd; prev[v]=u; heapq.heappush(pq,(nd,v))
    if dst not in dist: return None
    path=[dst]
    while path[-1]!=src: path.append(prev[path[-1]])
    return list(reversed(path)),dist[dst]
