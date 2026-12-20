"""A3. Hop-bounded DFS: simple cycles of at most L hops, ignoring time.

Only vertices greater than the start are visited, so each cycle is found once,
from its smallest vertex. Worst case O(n * d^L).
"""
from time import perf_counter

from .graph import SearchResult, out_of_budget


def bounded_cycles(g, L, budget=None):
    """Cycles are vertex tuples starting at their smallest vertex."""
    deadline = perf_counter() + budget if budget is not None else float("inf")
    ptr, adj = g.simple()
    res = SearchResult()
    steps = 0
    for s in range(g.n):
        path, pos = [s], [ptr[s]]
        while path:
            i = pos[-1]
            if i == ptr[path[-1] + 1]:
                path.pop()
                pos.pop()
                continue
            pos[-1] = i + 1
            steps += 1
            if not steps & 4095 and out_of_budget(res, deadline):
                res.finished = False
                res.edges_explored = steps
                return res
            w = adj[i]
            if w == s:
                res.cycles.append(tuple(path))
            elif w > s and len(path) < L and w not in path:
                path.append(w)
                pos.append(ptr[w])
    res.edges_explored = steps
    return res


def transfers_on(g, cycles):
    """Transfers flagged by vertex cycles: every transfer between consecutive
    accounts, since without time there is no way to choose between them."""
    hops = {(c[i - 1], c[i]) for c in cycles for i in range(len(c))}
    return {e for u, v, e in zip(g.src, g.dst, g.eid) if (u, v) in hops}
