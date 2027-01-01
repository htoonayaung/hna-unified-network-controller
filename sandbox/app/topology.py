from .models import Device, DirectedLink, Tunnel
MB=1_000_000
def _link(a,b,mbps,metric=10):
    return [DirectedLink(f"{a}->{b}",f"{a}-{b}",a,b,f"Gi0/1",f"Gi0/1",te_metric=metric,reservable_bps=mbps*MB,unreserved_bps=[mbps*MB]*8),
            DirectedLink(f"{b}->{a}",f"{a}-{b}",b,a,f"Gi0/1",f"Gi0/1",te_metric=metric,reservable_bps=mbps*MB,unreserved_bps=[mbps*MB]*8)]
def diamond():
    devs=[Device(x,x,router_id=f"10.0.0.{i+1}") for i,x in enumerate(["PE1","P1","P2","PE2"])]
    links=_link("PE1","P1",10)+_link("P1","PE2",10)+_link("PE1","P2",100)+_link("P2","PE2",100)
    tunnels=[Tunnel("PE1:1","PE1","PE2","tunnel1","up",7,7,20*MB,"dynamic",["PE1","P2","PE2"],["PE1","P2","PE2"])]
    return devs,links,tunnels
def r1_r10():
    names=[f"R{i}" for i in range(1,11)]
    devs=[Device(x,x,router_id=f"10.0.1.{i}") for i,x in enumerate(names,1)]
    pairs=[(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8),(8,9),(9,10),(1,10),(2,5),(3,7),(4,8),(5,9),(1,5),(6,10),(2,8),(3,9)] #18
    links=[]
    for a,b in pairs: links+=_link(f"R{a}",f"R{b}",1000)
    tunnels=[Tunnel(f"R{a}:{n}",f"R{a}",f"R{b}",f"tunnel{n}","up",7,7,50*MB) for n,(a,b) in enumerate([(1,10),(1,5),(2,9),(3,8),(4,10),(5,10)],1)]
    return devs,links,tunnels
def all_mock():
    d1,l1,t1=diamond(); d2,l2,t2=r1_r10(); return d1+d2,l1+l2,t1+t2
