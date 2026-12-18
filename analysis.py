"""
analysis.py -- turn results/e1_raw.csv into the tables used in Section 4 of the report.
Usage: py analysis.py
"""
import csv
import math


def load(path):
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            for k, v in list(r.items()):
                if v == "":
                    r[k] = None
                else:
                    try:
                        r[k] = float(v) if (
                            "." in v or "e" in v.lower()) else int(v)
                    except ValueError:
                        pass
            rows.append(r)
    return rows


def wilson(k, n, z=1.96):
    """Share k/n with a 95% Wilson confidence interval."""
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, c - h, c + h


def mean_se(xs):
    """Mean and standard error."""
    n = len(xs)
    if n == 0:
        return float("nan"), float("nan")
    m = sum(xs) / n
    if n < 2:
        return m, float("nan")
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return m, math.sqrt(var / n)


def pct(t):
    p, lo, hi = t
    return f"{100 * p:5.1f}% [{100 * lo:4.1f},{100 * hi:4.1f}]"


def print_e1(rows):
    Hs = sorted({r["H"] for r in rows})
    rs = sorted({r["rtarget"] for r in rows})

    print("\n== Table 1: share of BASE reservations with more than H links (pooled over r) ==")
    for H in Hs:
        found = [r for r in rows if r["H"] == H and r["BASE_found"]]
        k = sum(1 for r in found if r["BASE_hops"] > H)
        print(f"H={H}: {pct(wilson(k, len(found)))}  (n={len(found)})")
    found = [r for r in rows if r["H"] <= 4 and r["BASE_found"]]
    k = sum(1 for r in found if r["BASE_hops"] > r["H"])
    print(
        f"H <= 4 together: {k} of {len(found)} ({100 * k / len(found):.0f}%)")

    print("\n== Table 2: requests that get a valid reservation, among requests where a path "
          "with <= H links exists ==")
    print("r   H   N_feasible | PROP              | UNC (no hop limit)")
    for rt in rs:
        for H in Hs:
            feas = [r for r in rows if r["rtarget"] ==
                    rt and r["H"] == H and r["dist"] <= H]
            n = len(feas)
            prop = wilson(sum(r["PROP_found"] for r in feas), n)
            unc = wilson(sum(r["UNC_found"] for r in feas), n)
            print(f"{rt:<3} {H}   {n:5d}      | {pct(prop)} | {pct(unc)}")

    print("\n== Table 3: hours later than UNC (PROP end time - UNC end time), mean +- SE, "
          "when both found (pooled over r) ==")
    for H in Hs:
        xs = [r["PROP_te"] - r["UNC_te"] for r in rows
              if r["H"] == H and r["PROP_found"] and r["UNC_found"]]
        m, se = mean_se(xs)
        delay = mean_se([r["PROP_te"] - r["tE"]
                        for r in rows if r["H"] == H and r["PROP_found"]])[0]
        print(f"H={H}: {m:5.2f} +- {se:4.2f} (n={len(xs)});  PROP finishes on average "
              f"{delay:.1f} h after the earliest start")

    print("\n== Mean running time per request (ms), pooled over r ==")
    for H in Hs:
        sel = [r for r in rows if r["H"] == H]
        print(f"H={H}: " + "  ".join(f"{m} {mean_se([r[m + '_ms'] for r in sel])[0]:.2f}"
                                     for m in ("PROP", "BASE", "UNC")))


if __name__ == "__main__":
    rows = load("results/e1_raw.csv")
    print("rows:", len(rows))
    print_e1(rows)
