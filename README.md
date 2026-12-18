# CSC 500 code: how to run it and what numbers to expect

Needs Python 3 and networkx (`pip install networkx`). Put all files in ONE folder and keep these exact names:
adv_reservation.py, tests.py, experiments.py, analysis.py, extra.py

Run from inside that folder, in this order:

1. python3 tests.py           (1 second)
2. python3 experiments.py e1  (about 1.5 minutes; writes results/e1_raw.csv)
3. python3 analysis.py        (prints Tables 1-3 and running times)
4. python3 experiments.py e2  (about 1 minute; writes results/e2_raw.csv)
5. python3 extra.py sizes     (network size table, uses e2)
6. python3 extra.py loadh     (load r and hop limit H tables, uses e2)
7. python3 extra.py ba        (about 1.5 minutes; second topology, writes results/e3_ba_raw.csv)

Seeds are fixed, so everything except running times (ms) should match exactly.

## Expected numbers (they must match; times will differ on your computer)

### tests.py
Test 1 PASS. Test 2 PASS with trials 1000, found 389, none 611, base_found 397, base_violations 38.

### analysis.py (Erdos-Renyi, n=50, 5,000 runs)
Share of BASE reservations with more than H links:
H=2 54.5%, H=3 63.9%, H=4 50.4%, H=5 32.5%, H=6 20.6%

Requests that get a valid reservation (PROP, then UNC):
r=20: H=2 90.9 / 100.0, H=3 93.7 / 99.1, H=4 96.6 / 99.2, H=5 98.8 / 99.0, H=6 99.0 / 99.0
r=80: H=2 82.9 / 98.6, H=3 83.1 / 97.3, H=4 89.3 / 96.6, H=5 92.4 / 96.0, H=6 94.0 / 96.0

Hours PROP ends later than UNC: H=2 10.10, H=3 8.36, H=4 4.43, H=5 2.40, H=6 1.27

Running time: PROP is about 1.5 to 2.4 times slower than BASE (the ratio matches, the ms do not have to).

### extra.py sizes (E2, r=40, H=4, 80 runs per row)
n=25:  BASE>H 26.3%, PROP acc 95.0, UNC acc 95.0, delay 2.11 h
n=50:  48.8%, 98.8, 100.0, 5.63 h
n=100: 67.9%, 93.6, 100.0, 7.78 h
n=200: 79.4%, 90.0, 97.1, 8.14 h
n=400: 76.3%, 89.8, 100.0, 9.64 h
Mean PROP time grows from about 2 ms (n=25) to about 95 ms (n=400).

### extra.py ba (Barabasi-Albert, n=50)
Share of BASE reservations with more than H links:
H=2 48.3%, H=3 57.6%, H=4 43.6%, H=5 27.3%, H=6 14.1%
PROP valid share, r=20: 86.0, 88.1, 92.5, 94.8, 95.2   (UNC: 94.2, 95.3, 95.6, 95.6, 95.6)
PROP valid share, r=80: 73.9, 75.2, 82.7, 85.2, 87.8   (UNC: 89.4, 88.8, 88.3, 88.4, 88.4)
Hours later than UNC: 10.09, 8.66, 4.55, 2.21, 0.77

If a number differs by more than rounding, send me the table and I will help find out why.
