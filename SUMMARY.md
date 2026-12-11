# Summary — Minimum Spanning Tree Blitz: Fastest Solver Wins

- Slug: `u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa`
- Prize: $2 (10 places) · Closes: 16 Dec 08:00 WIB
  (2026-12-16T01:00:00Z) · Free entry
- Entry: `main.py`, Python 3.13, stdlib + opportunistic NumPy on
  large inputs (exact pure-Python fallback); `tests.py` verification.
- Contract: stdin one graph, `N M` then `M` undirected edges
  `u v w` (0-based, integer weights); print exact MST total or `-1`
  if disconnected. Ranked by least CPU vs a do-nothing control
  among entries passing all hidden cases (sparse, dense,
  equal-weight, near-limit, disconnected shapes).
- Design: Kruskal everywhere (Prim heap measured 3–10x slower in
  Python at every density). Small: bulk parse + tuple sort.
  Large: NumPy C parse + quicksort argsort + chunked tolist.
  Dense (`M>16N`): argpartition smallest `8N` edges, full-sort
  fallback if they do not connect. Sparse/disconnected: vectorised
  component-crossing filter after scanning 1/4 of sorted edges,
  repeated once. Union-find: `-size` at roots, path halving,
  same-parent shortcut. Sorted/reverse-sorted weights detected.
  Defensive: 1-based/out-of-range id compression, `N=10^9` with
  tiny `M` answered `-1` without allocation, multi-case input,
  int64-limit weights fall back to exact Python ints.
- Correctness: 400 brute-force tiny graphs; 600 random graphs x 10
  shapes vs independent Prim reference on both pure and NumPy paths
  (thresholds lowered in tests) + 30 dense NumPy cases; fixed and
  subprocess edge cases. All pass, exit 0. One filter-loop bug
  (premature break) was caught by these tests and fixed.
- Benchmarks (end-to-end vs naive Kruskal, answers identical):
  sparse N=200k/M=1M 0.73s vs 3.44s (4.7x); dense N=3k/M=2M 0.52s
  vs 5.27s (10x); equal N=100k/M=1M 0.46s vs 2.65s (5.7x);
  disconnected N=100k/M=500k 0.32s vs 1.62s (5x). Extra shapes:
  sorted/reverse 0.50/0.52s, two-clique adversarial 1.39s vs pure
  14.98s, complete N=2000 0.72s, chain N=500k 0.79s.
  Grader-style `python3 -P -s` from `/`, read-only copy: exit 0.
- Anchor: makefun anchor 6916da51da3f0e704e84381819a0b41f6449a0ea
  round 34742490
- Not pushed or submitted by the builder.
