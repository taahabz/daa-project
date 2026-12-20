"""Compare account-level cycles with strictly time-ordered transfer rings."""
import argparse
import csv
import heapq
import html
import io
import json
import time
import zipfile
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from itertools import islice
from pathlib import Path

import networkx as nx


@contextmanager
def source(path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            files = [n for n in archive.namelist() if n.endswith("_Trans.csv") and not Path(n).name.startswith(".")]
            if len(files) != 1:
                raise ValueError("Use a ZIP containing exactly one IBM *_Trans.csv")
            with archive.open(files[0]) as stream, io.TextIOWrapper(stream, encoding="utf-8-sig") as wrapped:
                yield wrapped
    else:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            yield stream


@lru_cache(maxsize=32768)
def minute(value):
    date = datetime.fromisoformat(value.replace("/", "-"))
    return date.toordinal() * 1440 + date.hour * 60 + date.minute


@dataclass(slots=True)
class Transfer:
    sender: tuple
    receiver: tuple
    when: int
    paid: Decimal
    received: Decimal
    pay_currency: str
    receive_currency: str
    label: bool


def transactions(stream):
    reader = csv.DictReader(stream, skipinitialspace=True)
    header = reader.fieldnames or []
    if header.count("Account") == 2:
        header[header.index("Account", header.index("Account") + 1)] = "Account.1"
    required = {"Timestamp","From Bank","Account","To Bank","Account.1","Amount Received",
                "Receiving Currency","Amount Paid","Payment Currency","Is Laundering"}
    missing = required.difference(header)
    if missing:
        raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing)))
    for r in reader:
        if any(not r.get(k) for k in required):
            raise ValueError(f"Incomplete transfer on CSV line {reader.line_num}")
        if r["Is Laundering"] not in {"0", "1"}:
            raise ValueError("Expected binary Is Laundering label")
        yield Transfer((r["From Bank"], r["Account"]), (r["To Bank"], r["Account.1"]),
                       minute(r["Timestamp"]), Decimal(r["Amount Paid"]), Decimal(r["Amount Received"]),
                       r["Payment Currency"], r["Receiving Currency"], r["Is Laundering"] == "1")


def components(graph):
    """Iterative Tarjan SCC decomposition. Each vertex and arc is visited once."""
    index, low = {}, {}
    stack, active = [], set()
    for root in graph:
        if root in index:
            continue
        index[root] = low[root] = len(index)
        stack.append(root)
        active.add(root)
        frames = [(root, iter(graph[root]))]
        while frames:
            node, edges = frames[-1]
            other = next(edges, None)
            if other is not None:
                if other not in index:
                    index[other] = low[other] = len(index)
                    stack.append(other)
                    active.add(other)
                    frames.append((other, iter(graph[other])))
                elif other in active:
                    low[node] = min(low[node], index[other])
                continue
            frames.pop()
            if frames:
                parent = frames[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                group = []
                while True:
                    item = stack.pop()
                    active.remove(item)
                    group.append(item)
                    if item == node:
                        break
                yield group


def ordered_rows(layers, witness=None):
    """Flag every event on at least one increasing traversal of this cycle."""
    flagged = set()
    for start in range(len(layers)):
        path = layers[start:] + layers[:start]
        earliest = -1
        bounds = []
        for events in path:
            pos = bisect_right(events, (earliest, float("inf")))
            if pos == len(events):
                break
            bounds.append(earliest)
            earliest = events[pos][0]
        else:
            if witness is not None and not witness:
                previous = -1
                for events in path:
                    previous, row = events[bisect_right(events, (previous, float("inf")))]
                    witness.append(row)
            latest = float("inf")
            for events, lower in zip(reversed(path), reversed(bounds)):
                right = bisect_left(events, (latest, -1))
                left = bisect_right(events, (lower, float("inf")))
                flagged.update(row for _, row in events[left:right])
                latest = events[right-1][0]
    return flagged


def fans(groups, peers, minutes):
    """Mark the union of time windows containing enough distinct counterparties."""
    flags = set()
    for events in groups.values():
        if len(events) < peers:
            continue
        events.sort()
        counts = Counter()
        left = 0
        marked = -1
        for right, (when, peer, _) in enumerate(events):
            counts[peer] += 1
            while events[left][0] < when - minutes:
                old = events[left][1]
                counts[old] -= 1
                if not counts[old]:
                    del counts[old]
                left += 1
            if len(counts) >= peers:
                for i in range(max(left, marked+1), right+1):
                    flags.add(events[i][2])
                marked = right
    return flags


def analyze(rows, args):
    begin = time.perf_counter()
    arcs, incoming, outgoing = defaultdict(list), defaultdict(list), defaultdict(list)
    graph = nx.DiGraph()
    for i, r in enumerate(rows):
        if r.sender == r.receiver:
            continue
        graph.add_edge(r.sender, r.receiver)
        arcs[r.sender, r.receiver].append((r.when, i))
        if 0 < r.paid <= args.max_amount:
            outgoing[r.sender, r.pay_currency].append((r.when, r.receiver, i))
        if 0 < r.received <= args.max_amount:
            incoming[r.receiver, r.receive_currency].append((r.when, r.sender, i))
    built = time.perf_counter()
    groups = [g for g in components(graph) if len(g) > 1]
    scc_done = time.perf_counter()
    static, temporal = set(), set()
    cycles = viable = 0
    temporal_seconds = 0.0
    witnesses = []
    for g in groups:
        sub = graph.subgraph(g).copy()
        for edge in sub.edges:
            arcs[edge].sort()
        # Unbounded NetworkX simple_cycles implements nonrecursive Johnson.
        for cycle in nx.simple_cycles(sub):
            cycles += 1
            if cycles > args.cycle_cap:
                raise ValueError("Cycle cap exceeded in a block. Increase --cycle-cap or reduce --block-size. No partial metrics reported.")
            layers = [arcs[cycle[i-1], node] for i, node in enumerate(cycle)]
            static.update(i for events in layers for _, i in events)
            temporal_start = time.perf_counter()
            witness = [] if len(witnesses) < 3 else None
            hits = ordered_rows(layers, witness)
            if witness:
                witnesses.append(witness)
            temporal_seconds += time.perf_counter() - temporal_start
            temporal.update(hits)
            viable += bool(hits)
    rings_done = time.perf_counter()
    fin = fans(incoming, args.peers, args.minutes)
    fout = fans(outgoing, args.peers, args.minutes)
    end = time.perf_counter()
    flags = {"Static cycles":static, "Temporal cycles":temporal, "Fan-in":fin, "Fan-out":fout,
             "Temporal or fan":temporal | fin | fout}
    return flags, witnesses, Counter(blocks=1, rows=len(rows), positive=sum(r.label for r in rows),
                          cyclic_sccs=len(groups), cycles=cycles, ordered_cycles=viable,
                          build_seconds=built-begin, tarjan_seconds=scc_done-built,
                          static_cycle_seconds=rings_done-scc_done-temporal_seconds, temporal_filter_seconds=temporal_seconds, fan_seconds=end-rings_done)


def report(path, result):
    esc = html.escape
    cells = lambda row: "<tr>" + "".join("<td>"+esc(str(v))+"</td>" for v in row)+"</tr>"
    metrics = "".join(cells([name]+[vals[k] for k in ("TP","FP","FN","precision","recall")])
                      for name, vals in result["metrics"].items())
    examples = "".join(cells(e) for e in result["examples"])
    rings = []
    for ring in result["ring_examples"]:
        steps = "".join(cells(step) for step in ring)
        rings.append("<details><summary>" + esc(" → ".join([step[1] for step in ring] + [ring[-1][2]])) +
                     "</summary><table><tr><th>CSV record<th>Sender<th>Receiver<th>Time<th>Amount paid<th>Label" + steps + "</table></details>")
    path.write_text("""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>RingTrace · Transaction review</title><style>body{font:16px/1.6 system-ui;color:#173431;background:#f2f6f4;margin:4vw auto;padding:0 3vw;max-width:1100px}h1{font:48px Georgia;margin-bottom:0}table{border-collapse:collapse;background:white;width:100%}td,th{padding:9px;text-align:left;border-bottom:1px solid #ddd}section{overflow:auto}pre{white-space:pre-wrap}</style>
<h1>RingTrace</h1><p>Transaction-level results for synthetic transfers. Flags indicate patterns for review.</p>"""
                    + "<h2>Detector comparison</h2><section><table><tr><th>Detector<th>True positives<th>False positives<th>False negatives<th>Precision<th>Recall"
                    + metrics + "</table></section><h2>Run details</h2><pre>" + esc(json.dumps({k:v for k,v in result.items() if k not in ('metrics','examples','ring_examples')},indent=2))
                    + "</pre><h2>Time-ordered rings</h2><section>" + ("".join(rings) or "No time-ordered rings in this run.") + "</section><h2>Example flagged transfers</h2><section><table><tr><th>CSV record<th>Sender<th>Receiver<th>Dataset label<th>Detectors"
                    + examples + "</table></section>",encoding="utf-8")


def run_analysis(args):
    started = time.perf_counter()
    total, scores, examples = Counter(), defaultdict(Counter), []
    rings = []
    with source(args.input) as f:
        reader = islice(transactions(f), args.limit)
        while rows := list(islice(reader,args.block_size)):
            flags, witnesses, counts = analyze(rows,args)
            for witness in witnesses[:max(0,10-len(rings))]:
                steps = []
                for i in witness:
                    r = rows[i]
                    day, minute_of_day = divmod(r.when,1440)
                    timestamp = f"{datetime.fromordinal(day):%Y-%m-%d} {minute_of_day//60:02}:{minute_of_day%60:02}"
                    steps.append([total["rows"]+i+1,"/".join(r.sender),"/".join(r.receiver),timestamp,
                                  f"{r.paid} {r.pay_currency}",int(r.label)])
                rings.append(steps)
            truth = {i for i,r in enumerate(rows) if r.label}
            for name, hits in flags.items():
                scores[name].update(TP=len(hits & truth), FP=len(hits-truth), FN=len(truth-hits))
            if len(examples) < 30:
                for i in heapq.nsmallest(30-len(examples), set().union(*flags.values())):
                    r = rows[i]
                    examples.append([total["rows"]+i+1, "/".join(r.sender), "/".join(r.receiver), int(r.label),
                                     ", ".join(n for n,h in flags.items() if i in h and n!="Temporal or fan")])
            total.update(counts)
    if not total["rows"]:
        raise ValueError("No transfers found")
    for v in scores.values():
        for metric, denominator in [('precision',v['TP']+v['FP']),('recall',total['positive'])]:
            v[metric] = round(v['TP']/denominator,6) if denominator else None
    result = dict(input=args.input.name,block_size=args.block_size,fan_minutes=args.minutes,
                  fan_distinct_peers=args.peers,fan_max_amount=str(args.max_amount),
                  **total,elapsed_seconds=round(time.perf_counter()-started,3),metrics=scores,examples=examples,ring_examples=rings)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--limit", type=int)
    p.add_argument("--block-size", type=int, default=10000)
    p.add_argument("--cycle-cap", type=int, default=100000)
    p.add_argument("--peers", type=int, default=5)
    p.add_argument("--minutes", type=int, default=60)
    p.add_argument("--max-amount", type=Decimal, default=Decimal(1000))
    p.add_argument("--output", type=Path, default=Path("results"))
    args = p.parse_args()
    if min(args.block_size,args.peers,args.cycle_cap,args.minutes) < 1 or (args.limit is not None and args.limit < 1) or args.max_amount <= 0:
        p.error("Limits and thresholds must be positive")
    try:
        result = run_analysis(args)
    except (ValueError, KeyError, ArithmeticError, zipfile.BadZipFile) as error:
        p.error(str(error))
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    report(args.output/"index.html",result)
    print(json.dumps({k:v for k,v in result.items() if k not in ("examples","ring_examples")},indent=2))


if __name__ == "__main__":
    main()
