"""A4. Temporal cycle search (the proposed method), and its control A3w.

Both return cycles as tuples of transfer ids (eid), in path order.
`path` holds vertices, so a path of L vertices closes into a cycle of L hops.
"""
from bisect import bisect_left, bisect_right
from time import perf_counter

from .graph import SearchResult, out_of_budget


def temporal_cycles(g, L, w, strict=True, budget=None):
    """A4: simple cycles of <= L hops whose times increase, all within w.

    Each cycle is found once, from its earliest transfer. With strict=False
    equal times are allowed, and a cycle whose times are all equal is reported
    only from its lowest eid.
    """
    deadline = perf_counter() + budget if budget is not None else float("inf")
    first = bisect_right if strict else bisect_left
    src, dst, time, eid, ptr = g.src, g.dst, g.time, g.eid, g.ptr
    res = SearchResult()
    steps = 0
    for e0 in range(g.m):
        s, v = src[e0], dst[e0]
        if s == v:
            continue
        t0 = time[e0]
        end = t0 + w
        path, used = [s, v], [eid[e0]]
        pos = [first(time, t0, ptr[v], ptr[v + 1])]
        while pos:
            i = pos[-1]
            if i == ptr[path[-1] + 1] or time[i] > end:
                pos.pop()
                path.pop()
                used.pop()
                continue
            pos[-1] = i + 1
            steps += 1
            if not steps & 4095 and out_of_budget(res, deadline):
                res.finished = False
                res.edges_explored = steps
                return res
            x = dst[i]
            if x == s:
                if time[i] > t0 or used[0] == min(min(used), eid[i]):
                    res.cycles.append((*used, eid[i]))
            elif len(path) < L and x not in path:
                path.append(x)
                used.append(eid[i])
                pos.append(first(time, time[i], ptr[x], ptr[x + 1]))
    res.edges_explored = steps
    return res


def windowed_cycles(g, L, w, budget=None):
    """A3w: simple cycles of <= L hops within w, in any time order.

    The start transfer must be the cycle's smallest by (time, eid), so each
    cycle is found once.
    """
    deadline = perf_counter() + budget if budget is not None else float("inf")
    src, dst, time, eid, ptr = g.src, g.dst, g.time, g.eid, g.ptr
    res = SearchResult()
    steps = 0
    for e0 in range(g.m):
        s, v = src[e0], dst[e0]
        if s == v:
            continue
        t0, id0 = time[e0], eid[e0]
        end = t0 + w
        path, used = [s, v], [id0]
        pos = [bisect_left(time, t0, ptr[v], ptr[v + 1])]
        while pos:
            i = pos[-1]
            if i == ptr[path[-1] + 1] or time[i] > end:
                pos.pop()
                path.pop()
                used.pop()
                continue
            pos[-1] = i + 1
            steps += 1
            if not steps & 4095 and out_of_budget(res, deadline):
                res.finished = False
                res.edges_explored = steps
                return res
            if time[i] == t0 and eid[i] < id0:
                continue
            x = dst[i]
            if x == s:
                res.cycles.append((*used, eid[i]))
            elif len(path) < L and x not in path:
                path.append(x)
                used.append(eid[i])
                pos.append(bisect_left(time, t0, ptr[x], ptr[x + 1]))
    res.edges_explored = steps
    return res
