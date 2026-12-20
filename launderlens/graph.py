"""Temporal multigraph stored as flat arrays, plus the shared result type.

Account v's outgoing transfers occupy positions ptr[v] .. ptr[v+1]-1, sorted by
(time, eid). Plain Python lists are used because the searches read one element
at a time, where lists are faster than numpy arrays.
"""
from dataclasses import dataclass, field
from time import perf_counter

import numpy as np


MAX_CYCLES = 5_000_000  # protects a 16 GB laptop; hitting it counts as DNF
MAX_STORED_HOPS = 30_000_000  # same, for Johnson, whose cycles can be very long


@dataclass
class SearchResult:
    cycles: list = field(default_factory=list)
    edges_explored: int = 0
    flagged: set | None = None  # used by A7, which finds transfers, not cycles
    stopped_by: str | None = None  # set only for the stored-hops limit
    finished: bool = True  # False = stopped by the time or cycle limit (DNF)


def out_of_budget(res, deadline):
    return perf_counter() > deadline or len(res.cycles) > MAX_CYCLES


class TemporalGraph:
    def __init__(self, n, src, dst, time, eid=None):
        src = np.asarray(src, dtype=np.int64)
        dst = np.asarray(dst, dtype=np.int64)
        time = np.asarray(time, dtype=np.int64)
        eid = np.arange(len(src)) if eid is None else np.asarray(eid, dtype=np.int64)
        order = np.lexsort((eid, time, src))
        self.n = n
        self.m = len(src)
        self._src, self._dst = src[order], dst[order]
        self._time, self._eid = time[order], eid[order]
        self.ptr = np.searchsorted(self._src, np.arange(n + 1)).tolist()
        self.src, self.dst = self._src.tolist(), self._dst.tolist()
        self.time, self.eid = self._time.tolist(), self._eid.tolist()

    def keep(self, mask):
        """Same accounts, only the transfers where mask is true."""
        return TemporalGraph(self.n, self._src[mask], self._dst[mask],
                             self._time[mask], self._eid[mask])

    def reversed(self):
        """Every transfer flipped, so fan-in becomes fan-out."""
        return TemporalGraph(self.n, self._dst, self._src, self._time, self._eid)

    def without_self_loops(self):
        ok = self._src != self._dst
        return self if ok.all() else self.keep(ok)

    def simple(self):
        """Simple projection (ptr, adj): one edge per ordered account pair,
        no self-loops, neighbours in increasing order."""
        ok = self._src != self._dst
        pairs = np.unique(self._src[ok] * self.n + self._dst[ok])
        ptr = np.searchsorted(pairs // self.n, np.arange(self.n + 1)).tolist()
        return ptr, (pairs % self.n).tolist()
