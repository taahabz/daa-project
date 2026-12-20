"""Does cutting the raw file into blocks leak the labels?

    python experiments/row_order.py HI-Small

Runs the cycle detectors on separate 10,000-transfer blocks, taken first in
file order and then in time order. Same code and settings both times, with no
time window. Not timed.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from experiments.run import open_dataset, save  # noqa: E402
from launderlens.bounded import bounded_cycles, transfers_on  # noqa: E402
from launderlens.graph import TemporalGraph  # noqa: E402
from launderlens.loops_first import loops_first  # noqa: E402
from launderlens.score import transaction_scores  # noqa: E402

BLOCK, L, NO_WINDOW = 10_000, 12, 10 ** 9


def main(name):
    d = open_dataset(name)
    file_order = np.arange(d.m)
    multi = [e for _, e in d.attempts if len(e) > 1]
    out = {"block": BLOCK, "L": L, "attempts": len(multi),
           "rows_out_of_time_order": int((np.diff(d.time) < 0).sum())}
    for label, order in (("file", file_order), ("time", np.lexsort((file_order, d.time)))):
        block_of = np.empty(d.m, dtype=np.int64)
        block_of[order] = file_order // BLOCK
        flags = {"A3": set(), "A4": set()}
        for i in range(0, d.m, BLOCK):
            rows = order[i:i + BLOCK]
            ids, flat = np.unique(np.concatenate([d.src[rows], d.dst[rows]]), return_inverse=True)
            g = TemporalGraph(len(ids), flat[:len(rows)], flat[len(rows):], d.time[rows], rows)
            flags["A3"] |= transfers_on(g, bounded_cycles(g, L).cycles)
            flags["A4"] |= loops_first(g, L, NO_WINDOW).flagged
        out[label] = {"attempts_in_one_block": sum(len(set(block_of[e].tolist())) == 1
                                                   for e in multi),
                      **{k: transaction_scores(v, d.label, d.attempts) for k, v in flags.items()}}
        print(label, out[label])
    save(name, "row_order", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset", choices=["HI-Small", "LI-Small", "MOCK"])
    main(ap.parse_args().dataset)
