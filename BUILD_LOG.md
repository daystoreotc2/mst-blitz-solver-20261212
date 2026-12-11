# Build log

- Read the brief (make.fun bounty page + requirements, fetched
  2026-12-12): Python 3.13 program, entrypoint `main.py` run as
  `python3 -P -s /bot/main.py`; one graph on stdin, `N M` then `M`
  undirected edges `u v w`, 0-based endpoints, integer weights;
  print exact MST total or `-1` when disconnected. Hidden suite
  mixes large sparse, dense, many-equal-weight, near-limit, and
  disconnected graphs; passing entries ranked by least CPU time
  net of a do-nothing control. Scaffolded with the local makefun
  CLI `init` (anchor 6916da51... round 34742490; ignored its
  outdated-kit download prompt, per standing instructions).
- Benchmarked approaches before writing the solver, on generated
  sparse (N=200k/M=1M), dense (N=3k/M=2M), equal-weight
  (N=100k/M=1M), and disconnected (N=100k/M=500k) graphs:
  tuple-sort Kruskal 5.7/7.9/2.5/2.4s; NumPy parse+argsort Kruskal
  1.8/1.8/0.56/0.49s; encoded-int-key Kruskal in between; Prim heap
  14/27/8.3/4.3s — rejected. SciPy `minimum_spanning_tree` also
  rejected: slower, and duplicate edges are summed by the sparse
  conversion, giving wrong totals.
- Profiled the NumPy path: quicksort `argsort` beats stable/radix
  (0.05s vs 0.22s on sparse); the Python union-find scan dominates
  sparse/disconnected, full `tolist()` dominates dense. Fixes:
  `-size`-at-root union-find with path halving and a same-parent
  shortcut; chunked `tolist()` (64k edges) so conversion stops at
  tree completion; `argpartition` smallest-`8N` shortcut for dense
  graphs with full-sort fallback; vectorised component-crossing
  filter of the remaining sorted edges after scanning a quarter,
  repeated once (helps sparse/equal/disconnected, guarded so it
  never runs when too few merges happened). NumPy import (~0.11s)
  only pays above ~2.5 MB input, measured across M=1k..300k.
- Wrote `main.py` (adaptive Kruskal, exact pure-Python fallback,
  defensive id compression / multi-case / huge-N handling) and
  `tests.py` (brute force, independent Prim reference, 10 random
  shapes through both paths with thresholds lowered, benchmarks).
  Tests caught one real bug — the filter loop broke instead of
  scanning the unfiltered remainder when it shrank below the filter
  threshold (20 NumPy-path failures); fixed and re-ran: all pass.
- Final numbers (end-to-end vs naive Kruskal, answers identical):
  sparse 0.73s vs 3.44s, dense 0.52s vs 5.27s, equal 0.46s vs
  2.65s, disconnected 0.32s vs 1.62s. Extra adversarial shapes
  verified vs the pure solver: sorted/reverse-sorted weights,
  two-clique + heavy bridge (partition fallback), complete graph
  N=2000, chain N=500k. Grader-style run exit 0, deterministic.
