"""A6. Brute force, for checking A1-A5 on tiny graphs only.

Works on a plain list of (u, v, t) transfers, where a transfer's id is its list
position. Deliberately simple and shares no code with the real algorithms.
"""
from itertools import permutations, product

# tests/test_algorithms.py compares every real detector with these functions on
# small random graphs. They try every possibility, so they are slow but easy to
# trust, and they serve as the reference answer.


def vertex_cycles(n, edges, L=None):
    """All simple cycles of 2..L hops, smallest vertex first."""
    pairs = {(u, v) for u, v, _ in edges}
    out = []
    for size in range(2, (L or n) + 1):
        for p in permutations(range(n), size):
            # Each cycle appears once per rotation; keep only the rotation that
            # starts at its smallest vertex. Then check every hop exists.
            if p[0] == min(p) and all((p[i - 1], p[i]) in pairs for i in range(size)):
                out.append(p)
    return out


def _edge_cycles(n, edges, L):
    """Every choice of concrete transfers around every simple cycle."""
    for p in vertex_cycles(n, edges, min(L, n)):
        hops = [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
        # Two accounts may have several transfers between them, so take every
        # combination: one transfer per hop.
        yield from product(*[[e for e, (u, v, _) in enumerate(edges) if (u, v) == h]
                             for h in hops])


def _rotations(c):
    return [c[i:] + c[:i] for i in range(len(c))]


def windowed(n, edges, L, w):
    out = set()
    for c in _edge_cycles(n, edges, L):
        times = [edges[e][2] for e in c]
        if max(times) - min(times) <= w:
            out.add(c)
    return out


def temporal(n, edges, L, w, strict=True):
    out = set()
    for c in windowed(n, edges, L, w):
        # The money can start anywhere on the loop, so the cycle counts if any
        # rotation has increasing times (non-decreasing when strict=False).
        for r in _rotations(c):
            ts = [edges[e][2] for e in r]
            if all(a < b or (not strict and a == b) for a, b in zip(ts, ts[1:])):
                out.add(c)
    return out


def same_component(n, edges):
    """reach[u][v] and reach[v][u], by Floyd-Warshall closure."""
    reach = [[i == j for j in range(n)] for i in range(n)]
    for u, v, _ in edges:
        reach[u][v] = True
    for k, i, j in product(range(n), repeat=3):
        reach[i][j] = reach[i][j] or (reach[i][k] and reach[k][j])
    return [[reach[i][j] and reach[j][i] for j in range(n)] for i in range(n)]


def fan_out_eids(n, edges, w, k):
    """Transfers lying in some window [t, t + w] where their sender pays at
    least k distinct others."""
    out = set()
    for s in range(n):
        mine = [(t, v, e) for e, (u, v, t) in enumerate(edges) if u == s and v != s]
        for start, _, _ in mine:
            inside = [(v, e) for t, v, e in mine if start <= t <= start + w]
            if len({v for v, _ in inside}) >= k:
                out.update(e for _, e in inside)
    return out
