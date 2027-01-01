"""R1–R10 synthetic lab derived from supplied schematic; never live telemetry."""
from uuid import UUID
from .domain import Link, Snapshot, utcnow

ENV=UUID(int=5000)
REVISION="hna-r1-r10-fixture-v1"
def rid(n): return UUID(int=n)
# physical endpoints, metric, synthetic reservable Mbps, state, quality
# R5-R8 has no visible metric in supplied drawing; 10 is a fixture assumption.
LINKS=(
 (1,2,10,100,"up","verified"),(1,6,100,50,"up","verified"),
 (2,3,10,100,"up","verified"),(2,6,100,50,"up","verified"),
 (2,7,10,100,"up","verified"),(3,4,10,100,"up","verified"),
 (3,5,10,100,"up","verified"),(4,5,10,100,"up","verified"),
 (4,9,10,100,"up","verified"),(4,10,10,100,"up","verified"),
 (5,7,10,100,"up","verified"),(5,8,10,100,"up","verified"),
 (5,9,10,100,"up","verified"),(6,7,100,50,"up","verified"),
 (6,8,100,50,"down","verified"),(7,8,200,50,"up","stale"),
 (8,9,100,50,"unknown","unknown"),(9,10,10,100,"up","verified"),
)
POSITIONS={1:(88,230),2:(250,90),3:(440,72),4:(675,72),5:(550,225),
           6:(250,370),7:(365,225),8:(450,370),9:(675,370),10:(845,225)}
TUNNELS=(
 (101,10,1,(10,4,5,3,2,1)),(110,1,10,(1,2,3,4,10)),
 (104,1,4,(1,2,3,4)),(401,4,1,(4,5,3,2,1)),(108,10,8,(10,9,5,8)),
)

def snapshot(now=None):
    now=now or utcnow()
    edges=[]
    for i,(a,b,metric,mbps,state,quality) in enumerate(LINKS,1):
        for j,(src,dst) in enumerate(((a,b),(b,a))):
            capacity=mbps*1_000_000
            available=capacity if quality=="verified" and state=="up" else None
            edges.append(Link(id=UUID(int=1000+i*2+j),physical_id=UUID(int=2000+i),
                src=rid(src),dst=rid(dst),metric=metric,reservable_bps=capacity,
                unreserved_bps=(available,)*8,state=state,quality=quality,observed_at=now))
    return Snapshot(id=UUID(int=5001),environment=ENV,observed_at=now,
                    nodes=tuple(rid(i) for i in range(1,11)),links=tuple(edges),complete=True)

def devices():
    return [{"id":str(rid(i)),"name":f"R{i}","role":"P / Core" if i in (5,7) else "PE",
             "vendor":"Cisco IOS (fixture)","management_status":"NOT_POLLED",
             "x":POSITIONS[i][0],"y":POSITIONS[i][1]} for i in range(1,11)]

def state(now=None):
    snap=snapshot(now)
    return {"mode":"SYNTHETIC","revision":REVISION,"snapshot":snap.model_dump(mode="json"),
            "devices":devices(),
            "tunnels":[{"id":f"Tunnel{t}","headend":str(rid(src)),"tailend":str(rid(dst)),
                        "configured_nodes":[str(rid(n)) for n in path],
                        "operational_state":"NOT_OBSERVED","requested_bps":None}
                       for t,src,dst,path in TUNNELS],
            "notes":["Synthetic capacities and failure states; no router polling.",
                     "R5–R8 metric 10 is assumed for this fixture.",
                     "Tunnel entries are design intent, not observed LSPs."]}
