#!/usr/bin/env python3
"""Verification for main.py: brute force + independent reference,
random graphs across every shape in the brief, subprocess end-to-end,
and large-input benchmarks. Exits non-zero on any failure."""

import itertools
import random
import subprocess
import sys
import time

sys.path.insert(0, ".")
import main as solver

FAIL = 0


def check(name, got, want):
    global FAIL
    if got != want:
        FAIL += 1
        print(f"FAIL {name}: got {got!r} want {want!r}")


def brute(n, edges):
    """Exact MST by enumerating all (n-1)-subsets (tiny graphs)."""
    if n <= 1:
        return 0
    best = None
    for combo in itertools.combinations(edges, n - 1):
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        ok = True
        for u, v, _w in combo:
            ru, rv = find(u), find(v)
            if ru == rv:
                ok = False
                break
            parent[ru] = rv
        if ok:
            total = sum(w for _u, _v, w in combo)
            if best is None or total < best:
                best = total
    return -1 if best is None else best


def reference(n, edges):
    """Independent Prim implementation (adjacency + heap)."""
    if n <= 1:
        return 0
    from heapq import heappop, heappush

    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        if u != v:
            adj[u].append((w, v))
            adj[v].append((w, u))
    seen = [False] * n
    seen[0] = True
    heap = list(adj[0])
    import heapq

    heapq.heapify(heap)
    total = taken = 0
    while heap and taken < n - 1:
        w, v = heappop(heap)
        if seen[v]:
            continue
        seen[v] = True
        total += w
        taken += 1
        for w2, to in adj[v]:
            if not seen[to]:
                heappush(heap, (w2, to))
    return total if taken == n - 1 else -1


def encode(n, edges):
    lines = [f"{n} {len(edges)}"] + [f"{u} {v} {w}" for u, v, w in edges]
    return ("\n".join(lines) + "\n").encode()


def run_subprocess(data):
    p = subprocess.run(
        [sys.executable, "-P", "-s", "main.py"],
        input=data, capture_output=True, cwd=".",
    )
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode())
    return p.stdout.decode().strip()


# ---- fixed cases -----------------------------------------------------
fixed = [
    (1, [], 0),
    (2, [(0, 1, 5)], 5),
    (2, [(0, 1, -3), (0, 1, 7)], -3),          # parallel + negative
    (3, [(0, 1, 1)], -1),                       # disconnected
    (3, [(0, 0, -100), (0, 1, 2), (1, 2, 3)], 5),  # self-loop ignored
    (4, [(0, 1, 10), (0, 2, 6), (0, 3, 5), (1, 3, 15), (2, 3, 4)], 19),
    (4, [(0, 1, 0), (1, 2, 0), (2, 3, 0), (0, 3, 9)], 0),  # zero weights
    (5, [(i, i + 1, 10**18) for i in range(4)], 4 * 10**18),  # huge total
]
for idx, (n, edges, want) in enumerate(fixed):
    check(f"fixed{idx}-sub", run_subprocess(encode(n, edges)), str(want))
    check(f"fixed{idx}-pure", solver.solve_pure(
        list(map(int, encode(n, edges).split()))), [str(want)])

# ---- brute force on tiny graphs --------------------------------------
rng = random.Random(20261212)
for trial in range(400):
    n = rng.randint(1, 8)
    m = rng.randint(0, 14)
    edges = [(rng.randrange(n), rng.randrange(n), rng.randint(-5, 9))
             for _ in range(m)] if n else []
    want = brute(n, edges)
    got = solver.solve_pure(list(map(int, encode(n, edges).split())))
    check(f"brute{trial}", got, [str(want)])

# ---- random graphs vs Prim reference, all brief shapes ---------------
shapes = []
for trial in range(600):
    kind = trial % 10
    if kind == 0:      # sparse
        n, m, wmax = rng.randint(2, 300), rng.randint(0, 900), 10**9
    elif kind == 1:    # dense
        n = rng.randint(2, 60)
        m, wmax = n * (n - 1) // 2, 1000
    elif kind == 2:    # many equal weights
        n, m, wmax = rng.randint(2, 200), rng.randint(0, 3000), 2
    elif kind == 3:    # disconnected: two halves, no bridge
        n, m, wmax = rng.randint(4, 200), rng.randint(0, 2000), 100
        half = n // 2
        edges = []
        for _ in range(m):
            base = 0 if rng.random() < 0.5 else half
            span = half if base == 0 else n - half
            edges.append((base + rng.randrange(span),
                          base + rng.randrange(span),
                          rng.randint(1, wmax)))
        shapes.append((n, edges))
        continue
    elif kind == 4:    # negative / zero weights
        n, m, wmax = rng.randint(2, 200), rng.randint(0, 2000), 0
        edges = [(rng.randrange(n), rng.randrange(n), rng.randint(-50, 50))
                 for _ in range(m)]
        shapes.append((n, edges))
        continue
    elif kind == 5:    # tree only / near-tree
        n = rng.randint(2, 500)
        m, wmax = n - 1 + rng.randint(0, 5), 10**6
    elif kind == 6:    # grid
        side = rng.randint(2, 25)
        n, edges = side * side, []
        for r in range(side):
            for c in range(side):
                if c + 1 < side:
                    edges.append((r * side + c, r * side + c + 1,
                                  rng.randint(1, 10)))
                if r + 1 < side:
                    edges.append((r * side + c, (r + 1) * side + c,
                                  rng.randint(1, 10)))
        shapes.append((n, edges))
        continue
    elif kind == 7:    # clique of tiny edges + heavy bridge (adversarial
        n = rng.randint(10, 80)  # for partition/filter shortcuts)
        half = n // 2
        edges = [(i, j, 1) for i in range(half) for j in range(i + 1, half)]
        edges += [(i, j, 2) for i in range(half, n)
                  for j in range(i + 1, n)]
        edges.append((0, n - 1, 10**6))
        shapes.append((n, edges))
        continue
    elif kind == 8:    # sorted by weight already
        n, m, wmax = rng.randint(2, 200), rng.randint(0, 2000), 1000
        edges = sorted(
            (rng.randrange(n), rng.randrange(n), rng.randint(1, wmax))
            for _ in range(m))
        edges = [(u, v, w) for u, v, w in edges]
        shapes.append((n, edges))
        continue
    else:              # reverse-sorted by weight
        n, m, wmax = rng.randint(2, 200), rng.randint(0, 2000), 1000
        edges = [(rng.randrange(n), rng.randrange(n), rng.randint(1, wmax))
                 for _ in range(m)]
        edges.sort(key=lambda e: -e[2])
        shapes.append((n, edges))
        continue
    edges = [(rng.randrange(n), rng.randrange(n), rng.randint(1, wmax))
             for _ in range(m)]
    shapes.append((n, edges))

for trial, (n, edges) in enumerate(shapes):
    want = reference(n, edges)
    got = solver.solve_pure(list(map(int, encode(n, edges).split())))
    check(f"random{trial}", got, [str(want)])

# ---- NumPy path exercised directly, thresholds lowered ---------------
try:
    import numpy as np
except Exception:
    np = None
if np is not None:
    old_chunk, old_filter = solver.CHUNK, solver.FILTER_MIN_REMAINING
    solver.CHUNK, solver.FILTER_MIN_REMAINING = 64, 200
    try:
        for trial, (n, edges) in enumerate(shapes):
            want = reference(n, edges)
            got = solver.solve_numpy(np, encode(n, edges))
            check(f"numpy{trial}", got, [str(want)])
        # dense partition path + adversarial fallback, larger
        for trial in range(30):
            n = rng.randint(50, 400)
            m = 40 * n
            edges = [(rng.randrange(n), rng.randrange(n),
                      rng.randint(1, 10**9)) for _ in range(m)]
            want = reference(n, edges)
            got = solver.solve_numpy(np, encode(n, edges))
            check(f"numpy-dense{trial}", got, [str(want)])
    finally:
        solver.CHUNK, solver.FILTER_MIN_REMAINING = old_chunk, old_filter
else:
    print("numpy unavailable: numpy-path tests skipped")

# ---- subprocess edges: empty, multi-case, 1-based, huge N ------------
check("empty", run_subprocess(b""), "")
check("multi", run_subprocess(
    b"2 1\n0 1 5\n3 2\n0 1 1\n1 2 2\n"), "5\n3")
check("one-based", run_subprocess(b"3 2\n1 2 4\n2 3 6\n"), "10")
check("huge-n", run_subprocess(b"1000000000 1\n0 1 5\n"), "-1")
check("no-trailing-newline", run_subprocess(b"2 1\n0 1 5"), "5")
check("crlf", run_subprocess(b"2 1\r\n0 1 5\r\n"), "5")

# ---- benchmarks (subprocess, end-to-end) -----------------------------
def gen(n, m, wmax, seed, lim=None):
    r = random.Random(seed)
    lim = lim or n
    out = [f"{n} {m}"]
    for i in range(1, lim):
        out.append(f"{i} {r.randrange(i)} {r.randint(1, wmax)}")
    for _ in range(m - (lim - 1)):
        out.append(f"{r.randrange(lim)} {r.randrange(lim)} "
                   f"{r.randint(1, wmax)}")
    return ("\n".join(out) + "\n").encode()


def naive(data):
    a = list(map(int, data.split()))
    n, m = a[0], a[1]
    edges = sorted(zip(a[4::3], a[2::3], a[3::3]))
    parent = list(range(n))
    size = [1] * n
    total = taken = 0
    for w, u, v in edges:
        ru, rv = u, v
        while parent[ru] != ru:
            ru = parent[ru]
        while parent[rv] != rv:
            rv = parent[rv]
        if ru != rv:
            if size[ru] < size[rv]:
                ru, rv = rv, ru
            parent[rv] = ru
            size[ru] += size[rv]
            total += w
            taken += 1
            if taken == n - 1:
                break
    return total if taken == n - 1 else -1


print("\nbenchmarks (end-to-end subprocess vs naive in-process):")
for name, data in [
    ("sparse N=200k M=1M", gen(200_000, 1_000_000, 10**9, 42)),
    ("dense  N=3k   M=2M", gen(3_000, 2_000_000, 10**9, 43)),
    ("equal  N=100k M=1M", gen(100_000, 1_000_000, 3, 44)),
    ("disc   N=100k M=500k", gen(100_000, 500_000, 1000, 45, lim=50_000)),
    ("small  N=2k   M=10k", gen(2_000, 10_000, 10**9, 46)),
]:
    t = time.perf_counter()
    got = run_subprocess(data)
    fast = time.perf_counter() - t
    t = time.perf_counter()
    want = naive(data)
    slow = time.perf_counter() - t
    check(f"bench-{name}", got, str(want))
    print(f"  {name}: {fast:.2f}s vs naive {slow:.2f}s "
          f"({slow / max(fast, 1e-9):.1f}x) answer={got}")

print(f"\n{'ALL PASS' if FAIL == 0 else f'{FAIL} FAILURES'}")
sys.exit(1 if FAIL else 0)
