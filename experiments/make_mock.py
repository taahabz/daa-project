"""Write MOCK files in the IBM format, to test the pipeline without the data.

The numbers they produce say nothing about the method: we chose the patterns.
Never report them.
"""
import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

HEADER = ("Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,"
          "Amount Paid,Payment Currency,Payment Format,Is Laundering")
KINDS = ["FAN-OUT", "FAN-IN", "GATHER-SCATTER", "SCATTER-GATHER", "CYCLE", "RANDOM",
         "BIPARTITE", "STACK"]


def shape(kind, r, pick):
    """Hops (u, v, stage); later stages happen later."""
    k = r.randint(4, 12)
    if kind == "CYCLE":
        a = pick(r.randint(2, 8))
        return [(a[i], a[(i + 1) % len(a)], i) for i in range(len(a))]
    if kind == "RANDOM":
        a = pick(k)
        return [(a[i], a[i + 1], i) for i in range(k - 1)]
    a = pick(2 * k + 2)
    left, right, s, t = a[:k], a[k:2 * k], a[-2], a[-1]
    return {"FAN-OUT": [(s, v, 0) for v in left],
            "FAN-IN": [(v, s, 0) for v in left],
            "GATHER-SCATTER": [(v, s, 0) for v in left] + [(s, v, 1) for v in right],
            "SCATTER-GATHER": [(s, v, 0) for v in left] + [(v, t, 1) for v in left],
            "BIPARTITE": [(u, r.choice(right), 0) for u in left],
            "STACK": [(u, v, 0) for u, v in zip(left, right)]
            + [(v, r.choice([s, t]), 1) for v in right]}[kind]


def write(folder, name="MOCK", n=20_000, m=200_000, per_kind=12, seed=7):
    r, g = random.Random(seed), np.random.default_rng(seed)
    start = datetime(2022, 9, 1)
    weight = 1 / np.arange(1, n + 1) ** 0.7
    weight /= weight.sum()
    rows = [(int(t), int(u), int(v), 0, None) for t, u, v in zip(
        g.integers(0, 10 * 1440, m), g.choice(n, m, p=weight),
        g.permutation(n)[g.choice(n, m, p=weight)])]
    attempt = 0
    for kind in KINDS:
        for _ in range(per_kind):
            t0 = r.randrange(0, 8 * 1440)
            for u, v, stage in shape(kind, r, lambda k: r.sample(range(n), k)):
                rows.append((t0 + stage * 400 + r.randrange(1, 400), u, v, 1, (attempt, kind)))
            attempt += 1
    for _ in range(per_kind * 10):  # laundering that belongs to no listed pattern
        u, v = r.sample(range(n), 2)
        rows.append((r.randrange(0, 10 * 1440), u, v, 1, None))
    rows.sort(key=lambda x: x[0])

    lines, groups = [HEADER], {}
    for t, u, v, bad, group in rows:
        amount = f"{r.lognormvariate(6, 1.5):.2f}"
        stamp = (start + timedelta(minutes=t)).strftime("%Y/%m/%d %H:%M")
        line = (f"{stamp},{u % 97:03d},8{u:08X},{v % 97:03d},8{v:08X},{amount},US Dollar,"
                f"{amount},US Dollar,{r.choice(['ACH', 'Cheque', 'Wire'])},{bad}")
        lines.append(line)
        if group:
            groups.setdefault(group, []).append(line)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}_Trans.csv").write_text("\n".join(lines) + "\n")
    (folder / f"{name}_Patterns.txt").write_text("\n".join(
        f"BEGIN LAUNDERING ATTEMPT - {kind}:  Mock\n" + "\n".join(g) +
        f"\nEND LAUNDERING ATTEMPT - {kind}\n" for (_, kind), g in groups.items()))


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--transfers", type=int, default=200_000)
    args = a.parse_args()
    write("data/mock", m=args.transfers)
