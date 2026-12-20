"""Run the experiments. One command per stage, in this order:

    python experiments/run.py check    HI-Small
    python experiments/run.py tune     HI-Small    # writes results/frozen.json
    python experiments/run.py accuracy HI-Small
    python experiments/run.py scaling  HI-Small
    python experiments/run.py ablation HI-Small
    python experiments/run.py accuracy LI-Small    # once, frozen settings

Use MOCK in place of a dataset name to try the pipeline on generated data.
Output goes to results/<dataset>/. Scaling resumes where it stopped.
"""
import argparse
import gc
import json
import platform
import statistics
import sys
import tracemalloc
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from launderlens import graph as graph_module  # noqa: E402
from launderlens.bounded import bounded_cycles, transfers_on  # noqa: E402
from launderlens.fan import fan_out, gather_scatter, scatter_gather  # noqa: E402
from launderlens.johnson import johnson  # noqa: E402
from launderlens.load import load  # noqa: E402
from launderlens.loops_first import loops_first  # noqa: E402
from launderlens.scc import scc_filter, tarjan  # noqa: E402
from launderlens.score import attempts_caught, transaction_scores  # noqa: E402
from launderlens.temporal import temporal_cycles, windowed_cycles  # noqa: E402

CONFIG = json.loads((ROOT / "experiments/config.json").read_text())
BUDGET = CONFIG["budget_seconds"]
STRICT = CONFIG["strict_time"]


def open_dataset(name):
    return load(ROOT / "data" / ("mock" if name == "MOCK" else "raw"), name)


def out_dir(name):
    d = ROOT / "results" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def frozen_path(name):
    return out_dir(name) / "frozen.json" if name == "MOCK" else ROOT / "results/frozen.json"


def frozen(name):
    p = frozen_path(name)
    if not p.exists():
        sys.exit("Run `tune` first (on HI-Small, or MOCK for a trial run).")
    return json.loads(p.read_text())


def save(name, stage, data):
    data = {"dataset": name, "is_mock": name == "MOCK", "python": platform.python_version(),
            "machine": platform.processor(), "config": CONFIG, **data}
    (out_dir(name) / f"{stage}.json").write_text(json.dumps(data, indent=1))
    print(f"saved results/{name}/{stage}.json")


def timed(fn):
    """Run a search once. Returns (result, summary)."""
    gc.collect()
    t = perf_counter()
    res = fn()
    dt = perf_counter() - t
    reason = None if res.finished else res.stopped_by or (
        "cycle limit" if len(res.cycles) > graph_module.MAX_CYCLES else "time")
    return res, {"seconds": dt, "finished": res.finished, "stopped_by": reason,
                 "edges_explored": res.edges_explored, "cycles": len(res.cycles)}


def median_run(fn):
    """Median time of the configured repeats. A DNF is not repeated."""
    runs = []
    for _ in range(CONFIG["repeats"]):
        res, s = timed(fn)
        del res
        runs.append(s)
        if not s["finished"]:
            return s
    return {**runs[0], "seconds": statistics.median(r["seconds"] for r in runs),
            "all_seconds": [r["seconds"] for r in runs]}


def peak_mb(fn):
    """Peak memory of the search alone. Separate run: tracemalloc slows Python."""
    gc.collect()
    tracemalloc.start()
    res = fn()
    peak = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    return peak if res.finished else None


def flagged_by(cycles):
    return {e for c in cycles for e in c}


def scored(d, flagged):
    return {**transaction_scores(flagged, d.label, d.attempts),
            "attempts": attempts_caught(flagged, d.attempts)}


def fan_graphs(g):
    """Built once and reused, because sorting 5M transfers twice is slow."""
    out = g.without_self_loops()
    return out, out.reversed()


def fan_detect(graphs, w, k):
    """A5. Returns (everything flagged, flagged by the two joins only)."""
    g, flipped = graphs
    outs, ins = fan_out(g, w, k), fan_out(flipped, w, k)  # fan-in = fan-out, flipped
    joins = flagged_by([x[3] for x in scatter_gather(g, outs, w, CONFIG["scatter_share"])]
                       + [x[1] for x in gather_scatter(ins, outs, w)])
    return flagged_by(a.eids for a in outs + ins) | joins, joins


# --------------------------------------------------------------------- stages

def check(name):
    d = open_dataset(name)
    day = d.time // 1440
    listed = {e for _, eids in d.attempts for e in eids}
    bad = int(d.label.sum())
    ptr, adj = d.graph().simple()
    sizes = np.bincount(tarjan(d.n, ptr, adj))
    real = d.src != d.dst
    cyc = []
    for kind, eids in d.attempts:
        if kind == "CYCLE" and eids:
            t = d.time[eids]
            cyc.append({"hops": len(eids), "hours": float(t.max() - t.min()) / 60,
                        "has_ties": len(set(t.tolist())) < len(t)})
    kinds = {}
    for kind, eids in d.attempts:
        c = kinds.setdefault(kind, {"attempts": 0, "transfers": 0})
        c["attempts"] += 1
        c["transfers"] += len(eids)
    info = {
        "accounts": d.n, "transfers": d.m, "laundering": bad, "laundering_rate": bad / d.m,
        "start": d.start, "days": float(d.time.max()) / 1440,
        "per_day": [{"day": int(i), "transfers": int((day == i).sum()),
                     "laundering": int(d.label[day == i].sum())} for i in np.unique(day)],
        "distinct_minutes": int(len(np.unique(d.time))),
        "laundering_in_patterns_share": len(listed) / bad if bad else None,
        "pattern_rows_unmatched": d.unmatched, "patterns": dict(sorted(kinds.items())),
        "cycle_attempts": cyc, "cycle_attempts_with_ties": sum(c["has_ties"] for c in cyc),
        "self_transfers": int((~real).sum()),
        "max_out_transfers": int(np.bincount(d.src[real]).max()),
        "max_in_transfers": int(np.bincount(d.dst[real]).max()),
        "largest_scc": int(sizes.max()), "accounts_on_no_loop": int((sizes == 1).sum())}
    save(name, "check", info)
    print(json.dumps({k: v for k, v in info.items() if k not in ("per_day", "cycle_attempts")},
                     indent=1))


def tune(name):
    if name.startswith("LI"):
        sys.exit("Settings are tuned on HI-Small only; LI-Small is the untouched test.")
    d = open_dataset(name)
    g = d.graph()
    f = scc_filter(g)
    # Progress is kept after every step, so an interrupted run can resume.
    partial = out_dir(name) / "tune_partial.json"
    old = json.loads(partial.read_text()) if partial.exists() else {}
    if old.get("config") != CONFIG:
        old = {}
    a4, runs, a5 = old.get("a4", []), old.get("runs", []), old.get("a5", [])
    keep = lambda: partial.write_text(json.dumps(
        {"config": CONFIG, "a4": a4, "runs": runs, "a5": a5}))
    cap = runs[-1]["L"] if runs else max(CONFIG["grid_L"])
    for w in CONFIG["grid_w_hours"]:
        if any(x["w_hours"] == w for x in a4):
            continue
        # One run at the largest L gives every smaller L. If it does not finish,
        # step L down; a wider window can never finish where a narrower did not.
        while True:
            res, s = timed(lambda: temporal_cycles(f, cap, w * 60, STRICT, BUDGET))
            runs.append({"L": cap, "w_hours": w, **s})
            print("A4", runs[-1], flush=True)
            if res.finished or cap == min(CONFIG["grid_L"]):
                break
            cap = max(x for x in CONFIG["grid_L"] if x < cap)
        if not res.finished:
            break
        for L in (x for x in CONFIG["grid_L"] if x <= cap):
            cycles = [c for c in res.cycles if len(c) <= L]
            a4.append({"L": L, "w_hours": w, "cycles": len(cycles),
                       **scored(d, flagged_by(cycles))})
        del res
        keep()
    graphs = fan_graphs(g)
    del g, f
    for w in CONFIG["grid_w_hours"]:
        for k in CONFIG["grid_k"]:
            if any(x["w_hours"] == w and x["k"] == k for x in a5):
                continue
            t = perf_counter()
            every, joins = fan_detect(graphs, w * 60, k)
            a5.append({"k": k, "w_hours": w, **scored(d, every), "joins": scored(d, joins)})
            keep()
            print("A5", w, k, f"{perf_counter() - t:.0f}s", *(
                f"P={x['precision'] or 0:.4f} R={x['recall']:.4f} F1={x['f1']:.4f}"
                for x in (a5[-1], a5[-1]["joins"])), flush=True)
    save(name, "tune", {"a4": a4, "a4_runs": runs, "a5": a5})
    partial.unlink()
    if not a4:
        sys.exit("A4 finished at no setting; nothing to freeze.")
    b4, b5 = max(a4, key=lambda r: r["f1"]), max(a5, key=lambda r: r["f1"])
    bj = max(a5, key=lambda r: r["joins"]["f1"])
    pick = {"tuned_on": name, "rule": "best F1 for each detector", "L": b4["L"],
            "w_hours": b4["w_hours"], "k": b5["k"], "fan_w_hours": b5["w_hours"],
            "join_k": bj["k"], "join_w_hours": bj["w_hours"]}
    frozen_path(name).write_text(json.dumps(pick, indent=1))
    print("frozen:", pick)


def accuracy(name):
    d, p = open_dataset(name), frozen(name)
    g = d.graph()
    t = perf_counter()
    f = scc_filter(g)
    scc_seconds = perf_counter() - t
    w = p["w_hours"] * 60
    rows, a3, a3_runs = {}, None, []
    for L in range(2, p["L"] + 1):  # largest L at which A3 finishes
        res, s = timed(lambda: bounded_cycles(f, L, BUDGET))
        a3_runs.append({"L": L, **s})
        print("A3", a3_runs[-1], flush=True)
        if not res.finished:
            break
        a3 = (L, res.cycles, s)
    del res
    same_L = a3[0] if a3 else p["L"]
    if a3:
        rows["A3"] = {"L": same_L, **a3[2], **scored(d, transfers_on(g, a3[1]))}
        del a3
    flagged = {}
    jobs = [("A3w", lambda: windowed_cycles(f, same_L, w, BUDGET), same_L),
            ("A4", lambda: temporal_cycles(f, same_L, w, STRICT, BUDGET), same_L)]
    if p["L"] != same_L:
        jobs.append(("A4 (full L)", lambda: temporal_cycles(f, p["L"], w, STRICT, BUDGET), p["L"]))
    for method, fn, L in jobs:
        res, s = timed(fn)
        rows[method] = {"L": L, "w_hours": p["w_hours"], **s}
        if res.finished:  # a partial answer is never scored
            flagged[method] = flagged_by(res.cycles)
            rows[method].update(scored(d, flagged[method]))
        print(method, s, flush=True)
        del res
    fans, graphs = {}, fan_graphs(g)
    del g, f
    for label, k, hours, part in (("A5", p["k"], p["fan_w_hours"], 0),
                                  ("A5 joins only", p["join_k"], p["join_w_hours"], 1)):
        t = perf_counter()
        fans[label] = fan_detect(graphs, hours * 60, k)[part]
        rows[label] = {"k": k, "w_hours": hours, "seconds": perf_counter() - t,
                       "finished": True, "cycles": None, **scored(d, fans[label])}
    best = "A4 (full L)" if "A4 (full L)" in flagged else "A4"
    for label in fans if best in flagged else ():
        rows["A4 + " + label] = {"seconds": rows[best]["seconds"] + rows[label]["seconds"],
                                 "finished": True, "cycles": rows[best]["cycles"],
                                 **scored(d, flagged[best] | fans[label])}
    save(name, "accuracy", {"settings": p, "scc_seconds": scc_seconds, "a3_runs": a3_runs,
                            "methods": rows})


def scaling(name):
    d, p = open_dataset(name), frozen(name)
    L, w = p["L"], p["w_hours"] * 60
    methods = {
        "A2": lambda g: johnson(g, BUDGET),
        "A3": lambda g: bounded_cycles(g, L, BUDGET),
        "A4": lambda g: temporal_cycles(g, L, w, STRICT, BUDGET),
        "A4 + SCC": lambda g: temporal_cycles(scc_filter(g), L, w, STRICT, BUDGET),
        "A7 + SCC": lambda g: loops_first(scc_filter(g), L, w, BUDGET)}
    key = {"L": L, "w": w, "budget": BUDGET, "repeats": CONFIG["repeats"], "strict": STRICT,
           "transfers": d.m}
    path = out_dir(name) / "scaling.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    rows = old.get("rows", []) if old.get("key") == key else []
    sizes = sorted({min(s, d.m) for s in CONFIG["slices"]})
    for size in sizes:
        todo = [m for m in methods if not any(r["method"] == m and r["m"] == size for r in rows)]
        if not todo:
            continue
        g, span = d.first(size)
        for m in todo:
            row = {"method": m, "m": size, "n": g.n, "span_minutes": span}
            if any(r["method"] == m and not r["finished"] for r in rows):
                row.update(finished=False, stopped_by="skipped: a smaller size did not finish")
            else:
                row.update(median_run(lambda: methods[m](g)))
                if row["finished"] and row["seconds"] < BUDGET / 10:
                    row["peak_mb"] = peak_mb(lambda: methods[m](g))
            rows.append(row)
            print(row, flush=True)
            save(name, "scaling", {"key": key, "rows": rows})


def ablation(name):
    d, p = open_dataset(name), frozen(name)
    g = d.graph()
    t = perf_counter()
    f = scc_filter(g)
    scc_seconds = perf_counter() - t
    active = lambda x: len(set(x.src) | set(x.dst))
    L, w = p["L"], p["w_hours"]
    out = {"accounts_before": active(g), "accounts_after": active(f), "transfers_before": g.m,
           "transfers_after": f.m, "scc_seconds": scc_seconds}
    r0, s0 = timed(lambda: temporal_cycles(g, L, w * 60, STRICT, BUDGET))
    r1, s1 = timed(lambda: temporal_cycles(f, L, w * 60, STRICT, BUDGET))
    out["cycles_lost"] = (len(set(r0.cycles) - set(r1.cycles))
                          if r0.finished and r1.finished else None)
    del r0, r1
    out["search_without_filter"], out["search_with_filter"] = s0, s1
    sweeps = [(x, w) for x in CONFIG["grid_L"]] + [(L, x) for x in CONFIG["grid_w_hours"]]
    out["runtime"] = []
    for L2, w2 in sorted(set(sweeps)):
        out["runtime"].append({"L": L2, "w_hours": w2, **median_run(
            lambda: temporal_cycles(f, L2, w2 * 60, STRICT, BUDGET))})
        print(out["runtime"][-1], flush=True)
    save(name, "ablation", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    stages = {f.__name__: f for f in (check, tune, accuracy, scaling, ablation)}
    ap.add_argument("stage", choices=stages)
    ap.add_argument("dataset", choices=["HI-Small", "LI-Small", "MOCK"])
    a = ap.parse_args()
    stages[a.stage](a.dataset)
