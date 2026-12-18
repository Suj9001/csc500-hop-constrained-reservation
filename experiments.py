"""
experiments.py -- workload generation and experiment runner (CSC 500 research project).

Design (paired comparison):
  * one random network + one set of background reservations per "instance"
  * background reservations are committed with the UNC method and H = infinity, the same way
    Balman et al. built their loaded networks, so no compared method is favoured
  * every test request is then answered by ALL methods on the SAME network state (nothing is committed)
  * all reservations returned are re-checked with check_feasible() (independent of the algorithms)

Usage:
  py experiments.py e1    # violation / acceptance / completion time vs H
  py experiments.py e2    # running time vs n, r, H
"""
import csv
import math
import random
import sys
import time
from fractions import Fraction

import networkx as nx

from adv_reservation import (
    Network, Request, Reservation, time_steps, solve, check_feasible)

METHODS = ("PROP", "BASE", "UNC")
# link capacities (Mbps-like units), uniform choice
CAPS = list(range(100, 501, 100))


# ----------------------------------------------------------------------------------------
def make_network(kind, n, rng, avg_deg=5):
    """Random connected topology.  Every undirected edge becomes two directed links with
    the same random capacity."""
    for attempt in range(100):
        seed = rng.randrange(10**9)
        if kind == "ER":
            g = nx.erdos_renyi_graph(n, avg_deg / (n - 1), seed=seed)
        elif kind == "BA":
            g = nx.barabasi_albert_graph(n, max(1, avg_deg // 2), seed=seed)
        else:
            raise ValueError(kind)
        if nx.is_connected(g):
            break
    else:                                    # fall back: largest component, relabelled
        comp = max(nx.connected_components(g), key=len)
        g = nx.convert_node_labels_to_integers(g.subgraph(comp))
        n = g.number_of_nodes()
    links = {}
    for u, v in g.edges():
        c = rng.choice(CAPS)
        links[(u, v)] = c
        links[(v, u)] = c
    return Network(g.number_of_nodes(), links), g


def random_request(net, rng, H, background=False):
    vs, vd = rng.sample(range(net.n), 2)
    Mmax = rng.choice([100, 200, 300, 400, 500])
    hours = rng.randint(5, 40)               # time needed at full speed
    if background:
        tE = rng.randint(0, 150)
        tL = tE + rng.randint(30, 100)
    else:
        tE = rng.randint(0, 100)
        # 100-hour search interval inside a 200-hour timeline
        tL = tE + 100
    return Request(vs, vd, Mmax, Mmax * hours, tE, tL, H)


def make_state(kind, n, r, rng):
    net, g = make_network(kind, n, rng)
    booked, attempts = [], 0
    while len(booked) < r and attempts < 40 * r:
        attempts += 1
        rq = random_request(net, rng, net.n, background=True)
        steps, snaps = time_steps(net, booked, rq.tE, rq.tL)
        res = solve(net, steps, snaps, rq, "UNC")
        if res is not None:
            # commit with an integer end time
            te = math.ceil(res.te)
            booked.append(Reservation(res.M, res.ts, te, res.path))
    return net, booked


def hop_distance(net, vs, vd):
    """Fewest links from vs to vd, ignoring bandwidth (topology only)."""
    from collections import deque
    dist, q = {vs: 0}, deque([vs])
    while q:
        u = q.popleft()
        if u == vd:
            return dist[u]
        for v, _ in net.adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                q.append(v)
    return 10**9


def evaluate(net, booked, base_req, Hs, rows, meta):
    """Answer one request (for each H) with every method on the same state."""
    for H in Hs:
        req = base_req._replace(H=H)
        steps, snaps = time_steps(net, booked, req.tE, req.tL)
        out = {}
        for m in METHODS:
            stats = {}
            t0 = time.perf_counter()
            res = solve(net, steps, snaps, req, m, stats)
            dt = time.perf_counter() - t0
            if res is not None:
                bad = check_feasible(net, booked, req, res,
                                     enforce_hops=(m == "PROP"))
                assert not bad, (m, req, res, bad)
            out[m] = (res, dt, stats.get("windows", 0))
        prop, base, unc = (out[m][0] for m in ("PROP", "BASE", "UNC"))
        # invariants (a failure means a bug, or a flaw in the correctness argument)
        if base is not None and len(base.path) - 1 <= H:
            assert prop is not None and prop.te <= base.te
        if prop is not None:
            assert unc is not None and unc.te <= prop.te
        row = dict(meta, H=H, steps=len(steps), n=net.n, r=len(booked), tE=req.tE,
                   dist=hop_distance(net, req.vs, req.vd), hours_at_Mmax=Fraction(req.D, req.Mmax).__float__())
        for m in METHODS:
            res, dt, nwin = out[m]
            row[m + "_windows"] = nwin
            row[m + "_found"] = int(res is not None)
            row[m + "_hops"] = (len(res.path) - 1) if res else ""
            row[m + "_te"] = float(res.te) if res else ""
            row[m + "_ms"] = dt * 1000
        rows.append(row)


def write_csv(path, rows):
    keys = list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


# ----------------------------------------------------------------------------------------
def e1(seed=2026, graphs=20, reqs=25, n=50, rs=(20, 80), Hs=(2, 3, 4, 5, 6), kinds=("ER",)):
    rows = []
    for kind in kinds:
        for r in rs:
            for gi in range(graphs):
                rng = random.Random(f"{seed}-{kind}-{r}-{gi}")
                net, booked = make_state(kind, n, r, rng)
                for qi in range(reqs):
                    evaluate(net, booked, random_request(net, rng, 0), Hs, rows,
                             dict(exp="E1", kind=kind, rtarget=r, graph=gi, req=qi))
                print(
                    f"  E1 {kind} r={r} graph {gi + 1}/{graphs}  (booked {len(booked)})", flush=True)
    write_csv("results/e1_raw.csv", rows)
    return rows


def e2(seed=2027, graphs=8, reqs=10, H=4):
    rows = []
    configs = [("n", dict(n=n, r=40), (H,)) for n in (25, 50, 100, 200, 400)] + \
              [("r", dict(n=50, r=r), (H,)) for r in (10, 20, 40, 80, 160)] + \
              [("H", dict(n=100, r=40), (2, 4, 6, 8, 10))]
    for vary, cfg, Hs in configs:
        for gi in range(graphs):
            rng = random.Random(f"{seed}-{vary}-{cfg['n']}-{cfg['r']}-{gi}")
            net, booked = make_state("ER", cfg["n"], cfg["r"], rng)
            for qi in range(reqs):
                evaluate(net, booked, random_request(net, rng, 0), Hs, rows,
                         dict(exp="E2", vary=vary, graph=gi, req=qi))
        print(f"  E2 {vary} {cfg}", flush=True)
    write_csv("results/e2_raw.csv", rows)
    return rows


if __name__ == "__main__":
    import os
    os.makedirs("results", exist_ok=True)
    which = sys.argv[1] if len(sys.argv) > 1 else "e1"
    t0 = time.time()
    (e1 if which == "e1" else e2)()
    print(f"done in {time.time() - t0:.1f} s")
