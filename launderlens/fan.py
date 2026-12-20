"""A5. Sliding-window fan-out / fan-in, and the joins built on them.

Run on the FULL graph, never on the SCC-filtered one: an account that only
scatters money may be on no cycle at all.
"""
from bisect import bisect_right
from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class FanAlert:
    centre: int
    start: int            # time of the first and last transfer
    end: int
    partners: frozenset   # accounts on the other side
    eids: frozenset


def fan_out(g, w, k):
    """Accounts paying >= k distinct others within w. Overlapping qualifying
    windows are merged into one alert. O(m) after sorting."""
    g = g.without_self_loops()
    dst, time, eid, ptr = g.dst, g.time, g.eid, g.ptr
    alerts = []
    for s in range(g.n):
        if ptr[s + 1] - ptr[s] < k:
            continue
        left, count, spans = ptr[s], {}, []
        for right in range(ptr[s], ptr[s + 1]):
            count[dst[right]] = count.get(dst[right], 0) + 1
            while time[right] - time[left] > w:
                d = dst[left]
                count[d] -= 1
                if not count[d]:
                    del count[d]
                left += 1
            if len(count) >= k:
                if spans and left <= spans[-1][1]:
                    spans[-1][1] = right
                else:
                    spans.append([left, right])
        for a, b in spans:
            alerts.append(FanAlert(s, time[a], time[b], frozenset(dst[a:b + 1]),
                                   frozenset(eid[a:b + 1])))
    return alerts


def fan_in(g, w, k):
    """Accounts paid by >= k distinct others within w."""
    return fan_out(g.reversed(), w, k)


def scatter_gather(g, fan_outs, w, share=0.5):
    """Fan-outs where at least `share` of the receivers (and at least 2) pay
    one common account later, each within w of being paid.
    Returns (source, collector, middle accounts, eids)."""
    found = []
    for a in fan_outs:
        paid = {}  # receiver -> [(time, eid)] from the source, in time order
        for i in range(bisect_right(g.time, a.start - 1, g.ptr[a.centre], g.ptr[a.centre + 1]),
                       g.ptr[a.centre + 1]):
            if g.time[i] > a.end:
                break
            if g.eid[i] in a.eids:
                paid.setdefault(g.dst[i], []).append((g.time[i], g.eid[i]))
        collectors = {}  # collector -> {middle: eids}
        for v, incoming in paid.items():
            for i in range(bisect_right(g.time, incoming[0][0], g.ptr[v], g.ptr[v + 1]),
                           g.ptr[v + 1]):
                t = g.time[i]
                if t > incoming[-1][0] + w:
                    break
                r = g.dst[i]
                before = [e for ti, e in incoming if ti < t <= ti + w]
                if before and r != v and r != a.centre:
                    collectors.setdefault(r, {}).setdefault(v, set()).update(before, [g.eid[i]])
        need = max(2, ceil(share * len(paid)))
        for r, mids in collectors.items():
            if len(mids) >= need:
                found.append((a.centre, r, frozenset(mids), frozenset().union(*mids.values())))
    return found


def gather_scatter(fan_ins, fan_outs, w):
    """A fan-in to x, then a fan-out from x that starts after the fan-in begins
    and no more than w after it ends. Returns (account, eids)."""
    outs = {}
    for o in fan_outs:
        outs.setdefault(o.centre, []).append(o)
    return [(i.centre, i.eids | o.eids)
            for i in fan_ins for o in outs.get(i.centre, ())
            if i.start < o.start <= i.end + w]
