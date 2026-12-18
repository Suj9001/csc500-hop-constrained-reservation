"""
tests.py -- validation of the implementation.

Test 1: the worked example from Progress Report 1 (known answers, H = 2 and H = 3).
Test 2: 1,000 tiny random instances: proposed algorithm vs brute-force oracle,
        plus relations that must hold between all methods.
Run:  python3 tests.py
"""
import random
from adv_reservation import (Network, Request, Reservation, time_steps, solve, oracle,
                             check_feasible, min_free_on_path, simple_paths, INF)

METHODS = ("PROP", "BASE", "UNC")


def report1_example():
    # S=0, A=1, B=2, T=3.  Links S->A, A->B, B->T have capacity 100; S->T has 50.
    net = Network(4, {(0, 1): 100, (1, 2): 100, (2, 3): 100, (0, 3): 50})
    # 60 on S->A->B->T, hours 0-4
    booked = [Reservation(60, 0, 4, (0, 1, 2, 3))]
    out = {}
    for H in (2, 3):
        req = Request(vs=0, vd=3, Mmax=100, D=500, tE=0, tL=10, H=H)
        steps, snaps = time_steps(net, booked, req.tE, req.tL)
        out[H] = {m: solve(net, steps, snaps, req, m) for m in METHODS}
    return net, booked, out


def test_report1():
    net, booked, out = report1_example()
    # H = 2: proposed gives M=50, hours 0-10, path S->T
    r = out[2]["PROP"]
    assert (r.M, r.ts, r.te, r.path) == (50, 0, 10, (0, 3)), r
    # H = 3: proposed gives M=100, hours 4-9, path S->A->B->T
    r = out[3]["PROP"]
    assert (r.M, r.ts, r.te, r.path) == (100, 4, 9, (0, 1, 2, 3)), r
    # H = 2: the reachable-set baseline returns the 3-hop path (a hop violation)
    r = out[2]["BASE"]
    assert (r.M, r.ts, r.te, r.path) == (100, 4, 9, (0, 1, 2, 3)), r
    assert len(r.path) - 1 > 2
    # unconstrained search ignores H
    r = out[2]["UNC"]
    assert (r.M, r.ts, r.te, r.path) == (100, 4, 9, (0, 1, 2, 3)), r
    print("Test 1 (Report 1 example): PASS")


# ----------------------------------------------------------------------------------------
def random_tiny_instance(rng):
    n = rng.randint(4, 7)
    p = rng.choice([0.35, 0.5, 0.7])
    links = {}
    for u in range(n):
        for v in range(n):
            if u != v and rng.random() < p:
                links[(u, v)] = rng.randint(2, 8)
    if not links:
        links[(0, 1)] = 5
    net = Network(n, links)
    # random feasible background reservations (made without using any of the algorithms)
    booked = []
    for _ in range(rng.randint(0, 6)):
        vs, vd = rng.sample(range(n), 2)
        paths = simple_paths(net, vs, vd, n)
        if not paths:
            continue
        path = rng.choice(paths)
        ts = rng.randint(0, 12)
        te = ts + rng.randint(2, 9)
        free = min_free_on_path(net, booked, path, ts, te)
        if free >= 1:
            booked.append(Reservation(rng.randint(1, int(free)), ts, te, path))
    vs, vd = rng.sample(range(n), 2)
    tE = rng.randint(0, 8)
    req = Request(vs=vs, vd=vd, Mmax=rng.randint(1, 8), D=rng.randint(1, 60),
                  tE=tE, tL=tE + rng.randint(3, 16), H=rng.choice([1, 2, 3, 4, n - 1]))
    return net, booked, req


def test_random(trials, seed):
    rng = random.Random(seed)
    stats = dict(trials=0, found=0, none=0, base_found=0,
                 base_violations=0, prop_worse_than_unc=0)
    for t in range(trials):
        net, booked, req = random_tiny_instance(rng)
        steps, snaps = time_steps(net, booked, req.tE, req.tL)
        res = {m: solve(net, steps, snaps, req, m) for m in METHODS}
        orc = oracle(net, booked, steps, req)
        ctx = f"trial {t}, seed {seed}, req {req}"

        # 1. proposed == brute force: same reservation (M, ts, te, number of hops), or both none
        prop, base, unc = res["PROP"], res["BASE"], res["UNC"]
        assert (prop is None) == (
            orc is None), ("found/none mismatch", ctx, prop, orc)
        if prop is not None:
            assert (prop.M, prop.ts, prop.te, len(prop.path)) == (
                orc.M, orc.ts, orc.te, len(orc.path)), (ctx, prop, orc)
            assert not check_feasible(net, booked, req, prop), (ctx, prop)
            stats["found"] += 1
        else:
            stats["none"] += 1

        # 2. every returned reservation is physically feasible (hop limit checked where promised)
        for m, enforce in (("BASE", False), ("UNC", False)):
            if res[m] is not None:
                assert not check_feasible(
                    net, booked, req, res[m], enforce_hops=enforce), (m, ctx, res[m])

        # 3. ordering between methods
        # baseline returned a valid path
        if base is not None and len(base.path) - 1 <= req.H:
            assert prop is not None and prop.te <= base.te, (
                "BASE valid but better than PROP", ctx)
        if prop is not None:
            assert unc is not None and unc.te <= prop.te, (
                "UNC worse than PROP", ctx, prop, unc)
            stats["prop_worse_than_unc"] += unc.te < prop.te

        # 4. no hop limit in practice (H = n-1): proposed and unconstrained agree on te, ts, M
        if req.H >= net.n - 1:
            assert (prop is None) == (
                unc is None), ("H=n-1 found/none mismatch", ctx)
            if prop is not None:
                assert (prop.M, prop.ts, prop.te) == (unc.M, unc.ts,
                                                      unc.te), ("H=n-1 mismatch", ctx, prop, unc)

        if base is not None:
            stats["base_found"] += 1
            stats["base_violations"] += (len(base.path) - 1 > req.H)
        stats["trials"] += 1
    return stats


if __name__ == "__main__":
    test_report1()
    s = test_random(1000, 1)
    print(f"Test 2: PASS  {s}")
