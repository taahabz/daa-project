"""A2. Johnson's algorithm: every simple cycle, O((n + m)(C + 1)), iterative.

A component is processed from its smallest vertex s. Then s is removed and SCCs
are recomputed inside what is left of that component only. Every start vertex
therefore lies on at least one cycle, which is what keeps the bound.
"""
from time import perf_counter

from . import graph as limits
from .graph import SearchResult, out_of_budget
from .scc import tarjan


def _components(vertices, ptr, adj, where, cid):
    """SCCs of size >= 2 among `vertices` (those with where[v] == cid).
    Returns the components and the number of edges scanned."""
    local = {v: i for i, v in enumerate(vertices)}
    sub_ptr, sub_adj, scanned = [0], [], 0
    for v in vertices:
        scanned += ptr[v + 1] - ptr[v]
        for i in range(ptr[v], ptr[v + 1]):
            if where[adj[i]] == cid:
                sub_adj.append(local[adj[i]])
        sub_ptr.append(len(sub_adj))
    groups = {}
    for v, c in zip(vertices, tarjan(len(vertices), sub_ptr, sub_adj)):
        groups.setdefault(c, []).append(v)
    return [c for c in groups.values() if len(c) > 1], scanned


def johnson(g, budget=None):
    """Cycles are vertex tuples starting at their smallest vertex."""
    deadline = perf_counter() + budget if budget is not None else float("inf")
    ptr, adj = g.simple()
    res = SearchResult()
    steps = extra = stored = 0
    where = [0] * g.n  # which live component a vertex is in; -1 = removed
    next_cid = 1
    todo, extra = _components(list(range(g.n)), ptr, adj, where, 0)
    blocked = [False] * g.n
    waiting = [set() for _ in range(g.n)]  # Johnson's B lists

    while todo:
        if perf_counter() > deadline:
            res.finished = False
            break
        comp = todo.pop()
        cid = next_cid
        next_cid += 1
        for v in comp:
            where[v] = cid
            blocked[v] = False
            waiting[v].clear()

        s = min(comp)
        path, pos, found = [s], [ptr[s]], [False]
        blocked[s] = True
        while path:
            v = path[-1]
            if pos[-1] < ptr[v + 1]:
                w = adj[pos[-1]]
                pos[-1] += 1
                steps += 1
                if not steps & 4095 and out_of_budget(res, deadline):
                    res.finished = False
                    break
                if where[w] != cid:
                    continue
                if w == s:
                    stored += len(path)
                    if stored > limits.MAX_STORED_HOPS:
                        res.finished, res.stopped_by = False, "memory limit"
                        break
                    res.cycles.append(tuple(path))
                    found[-1] = True
                elif not blocked[w]:
                    blocked[w] = True
                    path.append(w)
                    pos.append(ptr[w])
                    found.append(False)
            else:
                path.pop()
                pos.pop()
                if found.pop():
                    if found:
                        found[-1] = True
                    unblock = [v]
                    while unblock:
                        u = unblock.pop()
                        if blocked[u]:
                            blocked[u] = False
                            unblock.extend(waiting[u])
                            waiting[u].clear()
                else:
                    extra += ptr[v + 1] - ptr[v]
                    for i in range(ptr[v], ptr[v + 1]):
                        if where[adj[i]] == cid:
                            waiting[adj[i]].add(v)
        if not res.finished:
            break

        where[s] = -1
        comps, scanned = _components([v for v in comp if v != s], ptr, adj, where, cid)
        extra += scanned
        todo.extend(comps)

    res.edges_explored = steps + extra
    return res
