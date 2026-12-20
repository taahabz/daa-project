"""Read IBM AML files into integer arrays, and match the patterns file to rows.

A transfer's eid is its row number in the transactions CSV (0-based, header
excluded). The parsed arrays are cached next to the CSV.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .graph import TemporalGraph

COLUMNS = ["time", "from_bank", "from_acct", "to_bank", "to_acct", "received",
           "received_cur", "paid", "paid_cur", "format", "label"]
TIME_FORMAT = "%Y/%m/%d %H:%M"
CACHE_VERSION = 2


@dataclass
class Dataset:
    name: str
    src: np.ndarray
    dst: np.ndarray
    time: np.ndarray          # minutes since the first transfer
    label: np.ndarray         # True = laundering
    amount: np.ndarray        # amount paid, in its own currency
    currency: np.ndarray      # index into currencies
    currencies: np.ndarray
    accounts: np.ndarray      # "bank:account" for each account number
    start: str                # timestamp of minute 0
    attempts: list            # [(pattern type, eids)]
    unmatched: int            # patterns-file rows not found in the CSV

    @property
    def n(self):
        return len(self.accounts)

    @property
    def m(self):
        return len(self.src)

    def graph(self):
        return TemporalGraph(self.n, self.src, self.dst, self.time)

    def first(self, m):
        """Graph of the first m transfers by time, accounts renumbered, and the
        minutes it spans."""
        rows = np.lexsort((np.arange(self.m), self.time))[:m]
        ids, flat = np.unique(np.concatenate([self.src[rows], self.dst[rows]]),
                              return_inverse=True)
        t = self.time[rows]
        return (TemporalGraph(len(ids), flat[:len(rows)], flat[len(rows):], t, rows),
                int(t[-1] - t[0]))


def _read(source):
    return pd.read_csv(source, header=None, names=COLUMNS, dtype={
        "from_bank": np.int64, "to_bank": np.int64, "from_acct": str, "to_acct": str,
        "received": np.float64, "paid": np.float64, "received_cur": "category",
        "paid_cur": "category", "format": "category", "label": np.int8},
        skiprows=1 if isinstance(source, Path) else 0)


def _keys(df):
    return list(zip(df.time, df.from_bank, df.from_acct, df.to_bank, df.to_acct,
                    df.received, df.received_cur, df.paid, df.paid_cur, df.format))


def read_patterns(path):
    """[(type, DataFrame of rows)] from a *_Patterns.txt file."""
    from io import StringIO
    attempts, kind, lines = [], None, []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line.startswith("BEGIN LAUNDERING ATTEMPT"):
            kind, lines = line.split(" - ", 1)[1].split(":")[0].strip().upper(), []
        elif line.startswith("END LAUNDERING ATTEMPT"):
            attempts.append((kind, _read(StringIO("\n".join(lines)))))
            kind = None
        elif line and kind:
            lines.append(line)
    return attempts


def _match(df, patterns_path):
    """Turn patterns-file rows into eids. Identical rows are used up in order."""
    bad = df[df.label == 1]
    rows = {}
    for eid, key in zip(bad.index.tolist(), _keys(bad)):
        rows.setdefault(key, []).append(eid)
    attempts, unmatched = [], 0
    for kind, part in read_patterns(patterns_path):
        eids = []
        for key in _keys(part):
            if rows.get(key):
                eids.append(rows[key].pop(0))
            else:
                unmatched += 1
        attempts.append((kind, eids))
    return attempts, unmatched


def load(folder, name, cache=True):
    """Load <name>_Trans.csv, and <name>_Patterns.txt if it exists."""
    trans, patterns = Path(folder) / f"{name}_Trans.csv", Path(folder) / f"{name}_Patterns.txt"
    store = Path(folder) / f"{name}.cache.npz"
    stamp = str([CACHE_VERSION] + [(p.stat().st_size, p.stat().st_mtime_ns)
                                   for p in (trans, patterns) if p.exists()])
    if cache and store.exists():
        z = np.load(store, allow_pickle=False)
        if str(z["stamp"]) == stamp:
            parts = np.split(z["attempt_eids"], np.cumsum(z["attempt_sizes"])[:-1])
            return Dataset(name, z["src"], z["dst"], z["time"], z["label"], z["amount"],
                           z["currency"], z["currencies"], z["accounts"], str(z["start"]),
                           [(str(k), p.tolist()) for k, p in zip(z["attempt_kinds"], parts)],
                           int(z["unmatched"]))

    df = _read(trans)
    attempts, unmatched = _match(df, patterns) if patterns.exists() else ([], 0)
    when = pd.to_datetime(df.time, format=TIME_FORMAT)
    start = when.min()
    codes, accts = pd.factorize(pd.concat([df.from_acct, df.to_acct], ignore_index=True))
    banks = np.concatenate([df.from_bank, df.to_bank])
    key, ids = np.unique(banks * len(accts) + codes, return_inverse=True)
    accts = np.asarray(accts, dtype=str)
    names = np.array([f"{b}:{accts[c]}" for b, c in
                      zip((key // len(accts)).tolist(), (key % len(accts)).tolist())])
    d = Dataset(name, ids[:len(df)], ids[len(df):],
                ((when - start).dt.total_seconds() // 60).to_numpy(np.int64),
                df.label.to_numpy() == 1, df.paid.to_numpy(),
                df.paid_cur.cat.codes.to_numpy(),
                np.asarray(df.paid_cur.cat.categories, dtype=str), names,
                start.strftime(TIME_FORMAT), attempts, unmatched)
    if not cache:
        return d
    np.savez(store, stamp=stamp, src=d.src, dst=d.dst, time=d.time, label=d.label,
             amount=d.amount, currency=d.currency, currencies=d.currencies, accounts=d.accounts, start=d.start,
             attempt_kinds=np.array([k for k, _ in attempts], dtype=str),
             attempt_sizes=np.array([len(e) for _, e in attempts], dtype=np.int64),
             attempt_eids=np.array([x for _, e in attempts for x in e], dtype=np.int64),
             unmatched=unmatched)
    return d
