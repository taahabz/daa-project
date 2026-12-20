# Design

## Pipeline

```
CSV -> loader -> temporal graph --+--> A1 SCC filter --> A2 / A3 / A3w / A4 --+--> alerts --> scoring, dashboard
                                  |                                           |
                                  +--> A5 fan-in / fan-out (full graph) ------+
```

**A5 must use the full graph.** An account that only scatters money may sit on no loop at all, so the SCC filter would delete exactly what A5 looks for.

## Code layout

```
launderlens/
  graph.py        graph structure
  scc.py          A1 and the filter
  johnson.py      A2
  bounded.py      A3
  temporal.py     A4 and A3w
  loops_first.py  A7
  fan.py          A5 and joins
  brute.py        A6
  load.py         CSV and patterns-file parsing, caching
  score.py        metrics
experiments/      benchmark runner, chart scripts
tests/
dashboard/        static HTML/JS reading exported JSON
data/             not committed
results/          one JSON file per run
```

The dashboard is a static page with pre-exported JSON, so nothing is computed live during the defense.

## Graph structure

Edges are sorted by `(sender, time, eid)` and stored as flat parallel arrays: `dst`, `time`, `eid`, plus `ptr`, where account `v`'s outgoing edges occupy `ptr[v]` to `ptr[v+1]`. This takes O(n + m) space, and the first edge after time `t` is found by binary search in O(log d).

Two views are built from it:

- **Temporal multigraph:** every transfer kept. Used by A3w, A4 and A5.
- **Simple projection:** one edge per ordered account pair. Used by A1, A2 and A3, because parallel transfers do not create new account loops.

Self-transfers stay in the data and count in scoring, but the cycle searches ignore them. Our cycles have at least 2 hops.

## Algorithms

### A1. Tarjan's SCC: O(n + m)
Iterative. The filter keeps an edge only if **both ends are in the same SCC**. This is stronger than deleting singleton components and equally safe, since a cycle never leaves its SCC.

### A2. Johnson: O((n + m)(C + 1))
Iterative, on the simple projection, with a time budget. Recompute SCCs only within the component being processed; a full recomputation for every start vertex would break the bound.

### A3. Hop-bounded DFS: O(n · d^L) worst case
Simple projection. From each `s`, visit only vertices greater than `s`, so each cycle is found once, from its smallest vertex. Depth limit L.

A3 returns account loops, not transfers. It flags **every transfer between consecutive accounts on the loop**, because without time it cannot choose between them.

### A4. Temporal cycle search: O(m · dω^(L-1)) worst case, plus binary searches

```
for each edge e0 = (s, v, t0):
    path = [s, v]
    extend(v, t0)

extend(v, t_last):
    for each edge (v, x, t) with t_last < t <= t0 + w:
        if x == s:                             report the cycle
        else if len(path) < L and x not in path:   # path holds VERTICES
            push x; extend(x, t); pop x
```

- `path` holds **vertices**. A path of L vertices closes into a cycle of L hops, so `len(path) < L` is the right limit.
- **Exactly once:** times strictly increase, so a cycle has one earliest edge, and the search finds it only from there.
- **Prunes:** edges outside the window are never scanned past, because each list is sorted by time.

**Tied timestamps.** The default is strict (`<`). An optional non-strict mode (`<=`) allows ties; there, a cycle whose edges all share one time is reported only from its lowest `eid`. Whether we need it depends on the Phase 2 check.

### A3w. Window without order (control)
Same as A4, but the next edge can have any time in `[t0, t0 + w]`. The start edge must be the cycle's smallest by `(time, eid)`, so each cycle is found once.

For the same L and w, the flagged transfers are nested: **A4 ⊆ A3w ⊆ A3**. A3 to A3w shows what the window contributes; A3w to A4 shows what time order contributes.

### A7. Loops first, then time
A3's loops, each checked for a time-ordered trip inside the window. Same flags as strict A4, without branching on repeated transfers. The two-pass time check comes from RingTrace, our earlier prototype.

### A5. Fan-in / fan-out: O(m log m) sort, O(m) sweep
Two pointers over each sender's transfers, with a hash map counting distinct receivers inside the window. Flag when the count reaches k. Fan-in is the same, keyed on receiver.

- **Scatter-gather:** fan-out from `s`, then at least a set share of its receivers pay the same `r` later. Start with 50% and tune on HI-Small.
- **Gather-scatter:** fan-in to `x`, then fan-out from `x` starting after the fan-in begins, within the window.

### A6. Brute force
Tries every ordered choice of distinct vertices, fixing the smallest vertex first to remove rotations. The temporal version also tries every combination of parallel edges. Deliberately simple, sharing no code with A1-A4.

## Tests

Hundreds of random multigraphs with **n ≤ 6**. The proposal's n ≤ 10 means about 9.9 million permutations per graph, too slow in Python to repeat hundreds of times; n = 6 is 1,956.

| Algorithm | Must equal |
|---|---|
| A1 | Components from a brute-force "can u and v reach each other" check |
| A2 | All brute-force simple cycles |
| A3 | Brute-force simple cycles of length ≤ L |
| A4 | Brute-force temporal cycles of length ≤ L within w |
| A3w | Brute-force windowed cycles of length ≤ L |
| A2, A3, A3w, A4 with filter | The same algorithm without the filter |
| A5 | A direct recount over every window |

Also check that no cycle is reported twice and that A4 ⊆ A3w ⊆ A3. Hand-made cases: 2-hop loop, loop in the wrong time order, loop exactly at the window limit, loop of exactly L and L+1 hops, parallel edges, self-loop, all times tied.

## Correctness arguments for the report

1. Every cycle lies inside one SCC, so the filter loses nothing.
2. A4 reports only valid cycles: each condition in the definition is checked on the way.
3. A4 misses none: the edges of any valid cycle, taken from its earliest, pass every check in turn.
4. A4 repeats none: the earliest edge is unique.
