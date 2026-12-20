"""A7. Loops-first temporal search: the same flags as A4, found another way.

A3 lists account loops on the simple projection, then each loop is checked for
a time-ordered trip within the window. Repeated transfers between two accounts
are handled by binary search, not by trying every combination.

The earliest-arrival / latest-departure check comes from RingTrace, our earlier
prototype (in this repository's history). The time window is new; it requires
checking each possible first transfer separately.
"""
from bisect import bisect_left, bisect_right
from time import perf_counter

from .bounded import bounded_cycles

INF = float("inf")


def _check(hops, w, flagged):
    """Flag every transfer on some increasing trip round the loop within w.
    hops[i] is the sorted [(time, eid)] of hop i. Returns (found, work)."""
    found, work, k = False, 0, len(hops)
    for turn in range(k):
        path = hops[turn:] + hops[:turn]
        for t0, first in path[0]:
            end, t, earliest = t0 + w, t0, [t0]
            for events in path[1:]:  # earliest arrival after each hop
                work += 1
                i = bisect_right(events, (t, INF))
                if i == len(events) or events[i][0] > end:
                    break
                t = events[i][0]
                earliest.append(t)
            else:
                found = True
                flagged.add(first)
                latest = end + 1
                for j in range(k - 1, 0, -1):  # latest departure, backwards
                    events = path[j]
                    lo = bisect_right(events, (earliest[j - 1], INF))
                    hi = bisect_left(events, (latest, -1))
                    flagged.update(e for _, e in events[lo:hi])
                    work += hi - lo
                    latest = events[hi - 1][0]
    return found, work


def loops_first(g, L, w, budget=None):
    """result.flagged equals the set of transfers on A4's (strict) cycles.
    result.cycles holds the account loops that have a time-ordered trip."""
    begin = perf_counter()
    res = bounded_cycles(g, L, budget)
    res.flagged = set()
    if not res.finished:
        return res
    loops, res.cycles = res.cycles, []
    needed = {(c[i - 1], c[i]) for c in loops for i in range(len(c))}
    events = {}
    for u, v, t, e in zip(g.src, g.dst, g.time, g.eid):  # already in time order
        if (u, v) in needed:
            events.setdefault((u, v), []).append((t, e))
    for c in loops:
        if budget is not None and perf_counter() - begin > budget:
            res.finished = False
            break
        found, work = _check([events[c[i - 1], c[i]] for i in range(len(c))], w, res.flagged)
        res.edges_explored += work
        if found:
            res.cycles.append(c)
    return res
