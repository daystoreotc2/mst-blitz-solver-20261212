#!/usr/bin/env python3
"""Minimum Spanning Tree Blitz: exact MST total, as fast as possible.

Input (stdin): one graph -- a line ``N M``, then ``M`` undirected edges
``u v w`` with 0-based endpoints and integer weights. Output: one
integer, the exact total weight of the minimum spanning tree, or
``-1`` when the graph is not connected. (Extra graphs in the same
format, if present, are answered in sequence, defensively.)

Strategy (adaptive, always exact):

* Kruskal everywhere: in Python the edge sort is C-speed while Prim's
  heap / adjacency work is Python-level per edge, so Kruskal wins at
  every density measured (dense, sparse, equal-weight, disconnected).
* Small inputs: bulk ``map(int, split)`` parse, ``sorted(zip(...))``
  tuple sort, union-find scan with early stop after ``N-1`` accepts.
* Large inputs (when NumPy is importable): C text parse, quicksort
  ``argsort`` (faster than radix/stable here; already-sorted and
  reverse-sorted weights detected with two C scans), chunked
  ``tolist()`` conversion so conversion stops when the tree completes.
* Dense graphs (``M >> N``): ``argpartition`` isolates the ``8N``
  smallest edges and only those are sorted/scanned; if they do not
  connect the graph (adversarial shapes), fall back to the full sort.
* Sparse/disconnected graphs: after scanning a quarter of the sorted
  edges, the remainder is filtered vectorially to edges that still
  cross between components, shrinking the Python-level scan; repeated
  once on the shrunken remainder.
* Union-find stores ``-size`` at roots in a single list, path halving,
  plus a same-parent shortcut that skips most finds on rejected edges.

Weights and totals are Python ints in the pure path. The NumPy path
parses int64 and falls back to the exact pure path if any weight is
near the int64 limits. Vertex ids outside ``[0, N)`` are compressed
defensively instead of being trusted.
"""

import sys

NUMPY_MIN_BYTES = 2_500_000   # below this, NumPy import cost loses
CHUNK = 65_536                # edges converted/scanned per chunk
FILTER_MIN_REMAINING = 200_000
INT64_SAFE = 4_000_000_000_000_000_000


def scan(parent, edges, total, taken, need):
    """Kruskal scan over (w, u, v) triples in ascending w order.

    ``parent[x] < 0`` at a root and holds ``-size``; otherwise it is
    the parent pointer. Returns (total, taken); stops at ``need``.
    """
    for w, u, v in edges:
        if u == v:
            continue
        pu = parent[u]
        pv = parent[v]
        if pu >= 0 and pu == pv:
            continue  # same immediate parent => same component
        ru = u
        while parent[ru] >= 0:
            p = parent[ru]
            if parent[p] >= 0:
                parent[ru] = parent[p]
            ru = p
        rv = v
        while parent[rv] >= 0:
            p = parent[rv]
            if parent[p] >= 0:
                parent[rv] = parent[p]
            rv = p
        if ru != rv:
            if parent[ru] > parent[rv]:
                ru, rv = rv, ru
            parent[ru] += parent[rv]
            parent[rv] = ru
            total += w
            taken += 1
            if taken == need:
                break
    return total, taken


def solve_pure(a):
    """Exact solver over a flat list of ints; one or more cases."""
    out = []
    i = 0
    la = len(a)
    while i + 1 < la:
        n, m = a[i], a[i + 1]
        i += 2
        if n <= 1:
            out.append("0")
            i += 3 * max(m, 0)
            continue
        if m < n - 1:
            out.append("-1")
            i += 3 * max(m, 0)
            continue
        seg = a[i:i + 3 * m]
        i += 3 * m
        us = seg[0::3]
        vs = seg[1::3]
        ws = seg[2::3]
        # Defensive id handling: brief says 0-based ids in [0, N).
        lo = min(min(us), min(vs))
        hi = max(max(us), max(vs))
        if lo < 0 or hi >= n:
            if hi < 4 * n + 16 and lo >= 0:
                size = hi + 1  # e.g. 1-based ids: raw ids still work
            else:
                ids = {}
                us = [ids.setdefault(x, len(ids)) for x in us]
                vs = [ids.setdefault(x, len(ids)) for x in vs]
                size = len(ids)
        else:
            size = n
        edges = list(zip(ws, us, vs))
        edges.sort()
        total, taken = scan([-1] * size, edges, 0, 0, n - 1)
        out.append(str(total if taken == n - 1 else -1))
    return out


def solve_numpy(np, data):
    """Large-input solver. Returns a list of answer strings, or None
    to request the exact pure-Python fallback."""
    a = np.fromstring(data, dtype=np.int64, sep=" ")
    if a.size < 2:
        return []
    n, m = int(a[0]), int(a[1])
    if n <= 1:
        return ["0"]
    if m < n - 1:
        return ["-1"]
    if a.size != 2 + 3 * m:
        return None  # extra/truncated cases: pure path parses exactly
    u = a[2::3]
    v = a[3::3]
    w = a[4::3]
    if int(w.max(initial=0)) > INT64_SAFE or int(w.min(initial=0)) < -INT64_SAFE:
        return None
    lo = min(int(u.min(initial=0)), int(v.min(initial=0)))
    hi = max(int(u.max(initial=0)), int(v.max(initial=0)))
    if lo < 0 or hi >= n:
        if lo >= 0 and hi < 4 * n + 16:
            size = hi + 1
        else:
            both = np.concatenate([u, v])
            _, inv = np.unique(both, return_inverse=True)
            u = inv[:m]
            v = inv[m:]
            size = int(inv.max(initial=-1)) + 1
    else:
        size = n
    need = n - 1

    def scan_order(order, parent, total, taken):
        for pos in range(0, len(order), CHUNK):
            ii = order[pos:pos + CHUNK]
            total, taken = scan(
                parent,
                zip(w[ii].tolist(), u[ii].tolist(), v[ii].tolist()),
                total, taken, need,
            )
            if taken == need:
                break
        return total, taken

    # Dense: only the smallest ~8N edges can matter on random shapes.
    if m > 16 * n:
        k = min(m, max(8 * n, CHUNK))
        if k < m:
            part = np.argpartition(w, k)[:k]
            order = part[np.argsort(w[part])]
            total, taken = scan_order(order, [-1] * size, 0, 0)
            if taken == need:
                return [str(total)]
            # Adversarial shape: smallest k do not connect. Full sort.

    # Full order, with sorted / reverse-sorted shortcuts.
    if m > 1 and bool(np.all(w[:-1] <= w[1:])):
        order = np.arange(m)
    elif m > 1 and bool(np.all(w[:-1] >= w[1:])):
        order = np.arange(m - 1, -1, -1)
    else:
        order = np.argsort(w)

    parent = [-1] * size
    total = taken = 0
    # Current segment: either index array `order` into u/v/w, or
    # materialised sorted arrays cu/cv/cw after a filter pass.
    cu = cv = cw = None
    pos = 0
    seg_len = m
    filters_left = 2
    while taken < need and pos < seg_len:
        if filters_left and seg_len - pos > FILTER_MIN_REMAINING:
            stop = pos + (seg_len - pos) // 4
        else:
            stop = seg_len
        while pos < stop and taken < need:
            nxt = min(stop, pos + CHUNK)
            if cu is None:
                ii = order[pos:nxt]
                total, taken = scan(
                    parent,
                    zip(w[ii].tolist(), u[ii].tolist(), v[ii].tolist()),
                    total, taken, need,
                )
            else:
                total, taken = scan(
                    parent,
                    zip(cw[pos:nxt].tolist(), cu[pos:nxt].tolist(),
                        cv[pos:nxt].tolist()),
                    total, taken, need,
                )
            pos = nxt
        if taken >= need or pos >= seg_len:
            break
        if not filters_left or seg_len - pos <= FILTER_MIN_REMAINING:
            continue  # next pass scans the rest unfiltered
        filters_left -= 1
        if taken < 1024:
            # Too few merges: filtering would keep almost everything.
            filters_left = 0
            continue
        # Filter remaining edges to those crossing components.
        if cu is None:
            rem = order[pos:]
            ru_, rv_, rw_ = u[rem], v[rem], w[rem]
        else:
            ru_, rv_, rw_ = cu[pos:], cv[pos:], cw[pos:]
        par = np.array(parent, dtype=np.int64)
        roots = np.arange(size, dtype=np.int64)
        while True:
            p = par[roots]
            nxt_roots = np.where(p >= 0, p, roots)
            if bool((nxt_roots == roots).all()):
                break
            roots = nxt_roots
        keep = roots[ru_] != roots[rv_]
        cu, cv, cw = ru_[keep], rv_[keep], rw_[keep]
        seg_len = len(cw)
        pos = 0
    return [str(total if taken == need else -1)]


def main():
    data = sys.stdin.buffer.read()
    if not data.strip():
        return
    answers = None
    if len(data) >= NUMPY_MIN_BYTES:
        try:
            import numpy as np
        except Exception:
            np = None
        if np is not None:
            try:
                answers = solve_numpy(np, data)
            except Exception:
                answers = None  # exact pure path below
    if answers is None:
        answers = solve_pure(list(map(int, data.split())))
    if answers:
        sys.stdout.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
