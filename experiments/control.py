"""Follow-up checks on the accuracy results. Not timed.

    python experiments/control.py HI-Small

1. The A3w search does not finish at the frozen L, but the transfers it would
   flag can be derived exactly from A3's loops: a transfer is flagged if some
   window of length w holds it and at least one transfer for every hop.
2. Scores again without the data's artificial tail (after day 10).
3. Confirms that A7 flags exactly the same transfers as A4.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from experiments.run import (STRICT, fan_detect, fan_graphs, flagged_by, frozen,  # noqa: E402
                             open_dataset, save, scored)
from launderlens.bounded import bounded_cycles, transfers_on  # noqa: E402
from launderlens.loops_first import loops_first  # noqa: E402
from launderlens.scc import scc_filter  # noqa: E402
from launderlens.score import transaction_scores  # noqa: E402
from launderlens.temporal import temporal_cycles  # noqa: E402

MAIN_PERIOD = 10 * 1440  # minutes


def windowed_flags(g, cycles, w):
    """Transfers lying on some loop of `cycles` completed within w, any order."""
    hops = {(c[i - 1], c[i]) for c in cycles for i in range(len(c))}
    by_hop = {}
    for u, v, t, e in zip(g.src, g.dst, g.time, g.eid):
        if (u, v) in hops:
            by_hop.setdefault((u, v), []).append((t, e))
    flagged = set()
    for c in cycles:
        events = sorted((t, e, i) for i in range(len(c)) for t, e in by_hop[c[i - 1], c[i]])
        count, present, left, done = [0] * len(c), 0, 0, 0
        for right, (t, _, i) in enumerate(events):
            present += not count[i]
            count[i] += 1
            while t - events[left][0] > w:
                j = events[left][2]
                count[j] -= 1
                present -= not count[j]
                left += 1
            if present == len(c):  # flag this window, skipping what is already flagged
                flagged.update(e for _, e, _ in events[max(left, done):right + 1])
                done = right + 1
    return flagged


def main(name):
    d, p = open_dataset(name), frozen(name)
    g = d.graph()
    f = scc_filter(g)
    graphs = fan_graphs(g)
    del g
    w = p["w_hours"] * 60
    a3 = bounded_cycles(f, p["L"])
    a4 = temporal_cycles(f, p["L"], w, STRICT)
    flags = {"A3": transfers_on(f, a3.cycles), "A3w": windowed_flags(f, a3.cycles, w),
             "A4": flagged_by(a4.cycles),
             "A5 joins only": fan_detect(graphs, p["join_w_hours"] * 60, p["join_k"])[1]}
    assert loops_first(f, p["L"], w).flagged == flags["A4"]  # A7 = A4, on real data
    assert flags["A4"] <= flags["A3w"] <= flags["A3"]
    early = d.time < MAIN_PERIOD
    out = {"settings": p, "a7_flags_equal_a4": True, "all_days": {k: scored(d, v) for k, v in flags.items()},
           "first_10_days": {k: transaction_scores({e for e in v if early[e]}, d.label & early, [])
                             for k, v in flags.items()}}
    save(name, "control", out)
    for part in ("all_days", "first_10_days"):
        for k, r in out[part].items():
            print(part, k, {x: r[x] for x in ("flagged", "precision", "recall", "f1")},
                  r.get("attempts", {}).get("CYCLE", ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset", choices=["HI-Small", "LI-Small", "MOCK"])
    main(ap.parse_args().dataset)
