"""
adv_reservation.py  --  CSC 500 (F26) research project
Earliest-completion advance network reservation with a maximum-hop constraint.

What is in this file
  * time_steps()          : cut [tE, tL] into time steps and build one snapshot per step
  * hop_table()           : Algorithm 2 -- hop-limited widest-path table B[v][h]
  * earliest_completion() : Algorithm 1 -- search over time windows (outer layer, from Balman et al.)
  * solve()               : runs Algorithm 1 with one of three inner routines
        PROP : proposed method  (hop table, hop limit enforced by construction)
        BASE : reachable-set filter + widest path, as described in Balman Sec. VI.C
               (may return a path with more than H hops)
        UNC  : original Balman search, no hop awareness at all (reference)
  * oracle()              : brute force (all simple paths <= H hops) -- used only to test PROP
  * check_feasible()      : independent checker of the five feasibility constraints

Conventions: times, bandwidths and data sizes are integers.  Completion times are exact
Fractions (te = ts + D/M), so ties are compared exactly.  Nodes are 0..n-1.
"""
from collections import namedtuple, deque
from fractions import Fraction
import heapq

INF = float("inf")

Request = namedtuple("Request", "vs vd Mmax D tE tL H")
# path = tuple of nodes
Reservation = namedtuple("Reservation", "M ts te path")


class Network:
    """Directed network.  links = {(u, v): capacity}."""

    def __init__(self, n, links):
        self.n = n
        self.links = list(links.keys())                 # edge id -> (u, v)
        self.cap = [links[e] for e in self.links]       # edge id -> capacity
        self.eid = {e: i for i, e in enumerate(self.links)}
        self.adj = [[] for _ in range(n)]               # u -> [(v, edge id)]
        for i, (u, v) in enumerate(self.links):
            self.adj[u].append((v, i))


# ----------------------------------------------------------------------------------------
# Time steps and snapshots
# ----------------------------------------------------------------------------------------
def time_steps(net, booked, tE, tL):
    """Cut [tE, tL] at every reservation start/end.  Returns (steps, snaps).
    steps[k] = (start, end); snaps[k][e] = free bandwidth of link e during step k."""
    cuts = {tE, tL}
    for r in booked:
        for t in (r.ts, r.te):
            if tE < t < tL:
                cuts.add(t)
    cuts = sorted(cuts)
    steps = list(zip(cuts[:-1], cuts[1:]))
    active_edges = [[net.eid[e]
                     for e in zip(r.path, r.path[1:])] for r in booked]
    snaps = []
    for a, b in steps:
        free = list(net.cap)
        for r, edges in zip(booked, active_edges):
            if r.ts < b and r.te > a:                   # reservation covers this whole step
                for e in edges:
                    free[e] -= r.M
        snaps.append(free)
    return steps, snaps


# ----------------------------------------------------------------------------------------
# Inner routine 1 (proposed): hop-limited widest-path table   (Algorithm 2)
# ----------------------------------------------------------------------------------------
def hop_table(net, g, vs, H):
    """rows[h][v] = best bottleneck bandwidth from vs to v using at most h links.
    preds[h][v]  = (u, h-1): the cell the value came from (set only on a strict improvement).
    Stops early when a row does not change (all later rows would be identical)."""
    row = [0] * net.n
    row[vs] = INF
    rows, preds = [row], [[None] * net.n]
    for h in range(1, H + 1):
        prev, pprev = rows[-1], preds[-1]
        # "at most h hops": carry row h-1 forward
        cur, pcur = prev[:], pprev[:]
        changed = False
        for (u, v), bw in zip(net.links, g):
            c = prev[u] if prev[u] < bw else bw         # reads row h-1 only
            if c > cur[v]:                              # strict improvement only
                cur[v] = c
                pcur[v] = (u, h - 1)
                changed = True
        rows.append(cur)
        preds.append(pcur)
        if not changed:
            break
    return rows, preds


def trace(preds, vd, h):
    """Follow predecessor cells back from (vd, h).  Returns the node list vs ... vd."""
    path = [vd]
    v = vd
    while preds[h][v] is not None:
        u, h = preds[h][v]
        path.append(u)
        v = u
    return path[::-1]


def inner_hop(net, g, req):
    rows, preds = hop_table(net, g, req.vs, req.H)
    last = len(rows) - 1
    mu = rows[last][req.vd]                             # = B[vd][H]
    if mu <= 0:
        return 0, None
    M = min(mu, req.Mmax)
    # fewest hops reaching M
    h = next(h for h in range(1, last + 1) if rows[h][req.vd] >= M)
    return mu, trace(preds, req.vd, h)


# ----------------------------------------------------------------------------------------
# Inner routine 2 (baseline): reachable set + widest path (each node finalized once)
# ----------------------------------------------------------------------------------------
def reachable_set(net, vs, H):
    """Nodes within H hops of vs (topology only).  This is the pre-filter of [1], Sec. VI.C."""
    depth = {vs: 0}
    q = deque([vs])
    while q:
        u = q.popleft()
        if depth[u] == H:
            continue
        for v, _ in net.adj[u]:
            if v not in depth:
                depth[v] = depth[u] + 1
                q.append(v)
    return set(depth)


def widest_dijkstra(net, g, vs, vd, allowed=None):
    """Max-bandwidth path, one label per node (Dijkstra style).  Ties -> fewer hops.
    The tie rule makes the baseline slightly STRONGER, so violation rates are conservative."""
    width, hops, parent = {vs: INF}, {vs: 0}, {}
    heap, done = [(-INF, 0, vs)], set()
    while heap:
        negw, hp, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        if u == vd:
            break
        w = -negw
        for v, e in net.adj[u]:
            if v in done or (allowed is not None and v not in allowed):
                continue
            nw = w if w < g[e] else g[e]
            if nw <= 0:
                continue
            if nw > width.get(v, 0) or (nw == width[v] and hp + 1 < hops[v]):
                width[v], hops[v], parent[v] = nw, hp + 1, u
                heapq.heappush(heap, (-nw, hp + 1, v))
    if vd not in done:
        return 0, None
    path = [vd]
    while path[-1] != vs:
        path.append(parent[path[-1]])
    return width[vd], path[::-1]


# ----------------------------------------------------------------------------------------
# Outer layer: search over time windows (Algorithm 1)
# ----------------------------------------------------------------------------------------
def _key(res):
    """Smaller is better: earlier end, then later start, then fewer hops."""
    return (res.te, -res.ts, len(res.path) - 1)


def earliest_completion(steps, snaps, req, inner, stats=None):
    """inner(g) -> (mu, path) for the window snapshot g.  Returns a Reservation or None.
    If stats is a dict, stats['windows'] counts the windows sent to the inner routine."""
    D, Mmax = req.D, req.Mmax
    m = len(snaps[0]) if snaps else 0
    for i in range(len(steps)):                         # end step
        best = None
        gw = [INF] * m
        for j in range(i, -1, -1):                      # start step
            gw = [a if a < b else b for a, b in zip(
                gw, snaps[j])]   # the "o" operator
            d = steps[i][1] - steps[j][0]
            if d * Mmax < D:                            # too short even at Mmax
                continue
            if stats is not None:
                stats["windows"] = stats.get("windows", 0) + 1
            mu, path = inner(gw)
            if mu <= 0:
                continue
            M = min(mu, Mmax)
            if M * d >= D:
                ts = steps[j][0]
                cand = Reservation(M, ts, ts + Fraction(D, M), tuple(path))
                if best is None or _key(cand) < _key(best):
                    best = cand
        if best is not None:                            # stop at the first end step that works
            return best
    return None


def solve(net, steps, snaps, req, method, stats=None):
    if method == "PROP":
        def inner(g): return inner_hop(net, g, req)
    elif method == "BASE":
        allowed = reachable_set(net, req.vs, req.H)
        def inner(g): return widest_dijkstra(net, g, req.vs, req.vd, allowed)
    elif method == "UNC":
        def inner(g): return widest_dijkstra(net, g, req.vs, req.vd, None)
    else:
        raise ValueError(method)
    return earliest_completion(steps, snaps, req, inner, stats)


# ----------------------------------------------------------------------------------------
# Independent checks (do not use the snapshots or the hop table)
# ----------------------------------------------------------------------------------------
def min_free_on_path(net, booked, path, a, b):
    """Smallest free bandwidth on the path at any time in [a, b), from the raw reservations."""
    edges = [net.eid[e] for e in zip(path, path[1:])]
    users = []
    for r in booked:
        if r.ts < b and r.te > a:
            redges = {net.eid[e] for e in zip(r.path, r.path[1:])}
            if redges & set(edges):
                users.append((r, redges))
    cuts = {a, b}
    for r, _ in users:
        for t in (r.ts, r.te):
            if a < t < b:
                cuts.add(t)
    cuts = sorted(cuts)
    best = INF
    for x, y in zip(cuts, cuts[1:]):
        for e in edges:
            used = sum(r.M for r, re in users if r.ts <=
                       x and r.te >= y and e in re)
            best = min(best, net.cap[e] - used)
    return best


def check_feasible(net, booked, req, res, enforce_hops=True):
    """Return a list of violated constraints (empty list = feasible)."""
    bad = []
    p = res.path
    if p[0] != req.vs or p[-1] != req.vd:
        bad.append("endpoints")
    if len(set(p)) != len(p):
        bad.append("path repeats a node")
    if any((u, v) not in net.eid for u, v in zip(p, p[1:])):
        bad.append("missing link")
        return bad
    if res.M > req.Mmax:
        bad.append("M > Mmax")
    if not (req.tE <= res.ts < res.te <= req.tL):
        bad.append("time bounds")
    if res.M * (res.te - res.ts) < req.D:
        bad.append("data does not fit")
    if enforce_hops and len(p) - 1 > req.H:
        bad.append("more than H hops")
    if min_free_on_path(net, booked, p, res.ts, res.te) < res.M:
        bad.append("not enough free bandwidth")
    return bad


def simple_paths(net, vs, vd, H):
    out = []

    def dfs(u, path):
        if u == vd:
            out.append(tuple(path))
            return
        if len(path) - 1 == H:
            return
        for v, _ in net.adj[u]:
            if v not in path:
                path.append(v)
                dfs(v, path)
                path.pop()

    dfs(vs, [vs])
    return out


def oracle(net, booked, steps, req):
    """Brute force: every simple path with <= H hops, every window of steps.
    Bandwidth of each path/window comes from the raw reservations."""
    best = None
    s = len(steps)
    for p in simple_paths(net, req.vs, req.vd, req.H):
        for a in range(s):
            for b in range(a, s):
                d = steps[b][1] - steps[a][0]
                if d * req.Mmax < req.D:
                    continue
                mu = min_free_on_path(net, booked, p, steps[a][0], steps[b][1])
                M = min(mu, req.Mmax)
                if M > 0 and M * d >= req.D:
                    ts = steps[a][0]
                    cand = Reservation(M, ts, ts + Fraction(req.D, M), p)
                    if best is None or _key(cand) < _key(best):
                        best = cand
    return best
