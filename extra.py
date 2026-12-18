"""
extra.py -- the two extra experiments asked for in the Report 2 feedback.
Runs on top of experiments.py and adv_reservation.py; it does NOT overwrite e1_raw.csv or e2_raw.csv.

Usage:
  py extra.py ba       # same design as E1, but on Barabasi-Albert networks (another topology)
  py extra.py sizes    # summary table of E2 over network size n (needs results/e2_raw.csv)
  py extra.py loadh    # summary tables of E2 over load r and over H (needs results/e2_raw.csv)

Order to run:  py experiments.py e2   ->   py extra.py sizes
               py extra.py ba
"""
import os
import random
import sys
import time

from experiments import make_state, random_request, evaluate, write_csv
from analysis import load, print_e1, mean_se, wilson, pct


def run_ba(seed=2026, graphs=20, reqs=25, n=50, rs=(20, 80), Hs=(2, 3, 4, 5, 6)):
    """Same design as E1 (same n, r, H, number of networks and requests); only the topology changes."""
    rows = []
    for r in rs:
        for gi in range(graphs):
            rng = random.Random(f"{seed}-BA-{r}-{gi}")
            net, booked = make_state("BA", n, r, rng)
            for qi in range(reqs):
                evaluate(net, booked, random_request(net, rng, 0), Hs, rows,
                         dict(exp="E3", kind="BA", rtarget=r, graph=gi, req=qi))
            print(
                f"  BA r={r} graph {gi + 1}/{graphs}  (booked {len(booked)})", flush=True)
    os.makedirs("results", exist_ok=True)
    write_csv("results/e3_ba_raw.csv", rows)
    return rows


def summarize(rows, key, values, title):
    """One line per value of `key` (n, r or H): violation rate of BASE, acceptance of PROP and UNC
    (among requests where a path with <= H links exists), delay vs UNC, running time."""
    print(f"\n== {title} ==")
    print(f"{key:>4} | BASE>H | PROP acc | UNC acc | PROP-UNC (h) | ms: PROP  BASE  UNC | windows PROP")
    for v in values:
        sel = [r for r in rows if r[key] == v]
        found = [r for r in sel if r["BASE_found"]]
        viol = sum(1 for r in found if r["BASE_hops"] >
                   r["H"]) / len(found) if found else float("nan")
        feas = [r for r in sel if r["dist"] <= r["H"]]
        nf = len(feas)
        pa = sum(r["PROP_found"] for r in feas) / nf if nf else float("nan")
        ua = sum(r["UNC_found"] for r in feas) / nf if nf else float("nan")
        d = [r["PROP_te"] - r["UNC_te"]
             for r in sel if r["PROP_found"] and r["UNC_found"]]
        dm = mean_se(d)[0] if d else float("nan")
        ms = {m: mean_se([r[m + "_ms"] for r in sel])[0]
              for m in ("PROP", "BASE", "UNC")}
        win = mean_se([r["PROP_windows"] for r in sel])[0]
        print(f"{v:>4} | {100 * viol:5.1f}% | {100 * pa:6.1f}% | {100 * ua:5.1f}% | {dm:11.2f}  | "
              f"{ms['PROP']:9.2f} {ms['BASE']:5.2f} {ms['UNC']:5.2f} | {win:8.1f}   (n={len(sel)} runs)")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "ba"
    t0 = time.time()
    if which == "ba":
        rows = run_ba()
        print(f"done in {time.time() - t0:.1f} s")
        print("rows:", len(rows))
        print_e1(rows)
    elif which in ("sizes", "loadh"):
        rows = load("results/e2_raw.csv")
        if which == "sizes":
            sel = [r for r in rows if r["vary"] == "n"]
            summarize(sel, "n", sorted(
                {r["n"] for r in sel}), "E2: network size n (r = 40, H = 4)")
        else:
            sel = [r for r in rows if r["vary"] == "r"]
            summarize(sel, "r", sorted(
                {r["r"] for r in sel}), "E2: number of reservations r (n = 50, H = 4)")
            sel = [r for r in rows if r["vary"] == "H"]
            summarize(sel, "H", sorted(
                {r["H"] for r in sel}), "E2: hop limit H (n = 100, r = 40)")
    else:
        print(__doc__)
