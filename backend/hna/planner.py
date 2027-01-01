"""NetworkX adapter; no substitute algorithm if dependency missing."""
from time import monotonic
from .domain import Candidate, Result, DomainError, eligible, validate_snapshot

def compute(snapshot, request, now, *, max_candidates=1000, seconds=2.0):
    validate_snapshot(snapshot,request,now)
    try:
        import networkx as nx
    except ImportError as exc:
        raise DomainError("PLANNER_UNAVAILABLE","NetworkX dependency missing",503) from exc
    links = {e.id:e for e in snapshot.links if eligible(e,request,now)}
    deadline = monotonic() + seconds

    def choose(blocked_physical=(), blocked_nodes=(), required=()):
        graph = nx.DiGraph()
        graph.add_nodes_from(("router",n) for n in snapshot.nodes if n not in blocked_nodes)
        for edge in links.values():
            if edge.physical_id in blocked_physical or edge.src in blocked_nodes or edge.dst in blocked_nodes:
                continue
            graph.add_edge(("router",edge.src),("edge",edge.id),weight=edge.metric)
            graph.add_edge(("edge",edge.id),("router",edge.dst),weight=0)
        try:
            paths = nx.shortest_simple_paths(graph,("router",request.src),("router",request.dst),weight="weight")
            for index, path in enumerate(paths):
                if index >= max_candidates or monotonic() >= deadline:
                    return "SEARCH_LIMIT",None
                nodes = tuple(v for k,v in path if k=="router")
                ids = tuple(v for k,v in path if k=="edge")
                if tuple(n for n in nodes if n in required) != tuple(required):
                    continue
                return "FEASIBLE",Candidate(nodes=nodes,edge_ids=ids,metric=sum(links[i].metric for i in ids))
        except nx.NetworkXNoPath:
            pass
        return ("SEARCH_LIMIT" if monotonic() >= deadline else "NO_FEASIBLE_PATH"),None

    status,primary = choose(required=request.required_nodes)
    if primary is None or request.backup_mode=="none":
        return Result(status=status,primary=primary)
    blocked = {links[i].physical_id for i in primary.edge_ids} if request.backup_mode=="link" else set()
    nodes = set(primary.nodes[1:-1]) if request.backup_mode=="node" else set()
    # Required nodes constrain primary only; common physical links excluded in link mode.
    backup_status,backup = choose(blocked,nodes)
    return Result(status=status,primary=primary,backup_status=backup_status,backup=backup)
