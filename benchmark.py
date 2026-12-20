"""Measure the same IBM file prefixes using the same block and detector settings."""
import argparse
import json
from decimal import Decimal
from pathlib import Path
from statistics import median
from types import SimpleNamespace

from analyzer import run_analysis

ROOT = Path(__file__).resolve().parent


def benchmark(source, sizes, repeats):
    measurements = []
    for size in sizes:
        args = SimpleNamespace(input=source, limit=size, block_size=10000, cycle_cap=100000,
                               max_amount=Decimal(1000), minutes=60, peers=5)
        trials = [run_analysis(args) for _ in range(repeats)]
        if any(t["metrics"] != trials[0]["metrics"] for t in trials):
            raise ValueError("Detector results differed between repetitions")
        times = [t["elapsed_seconds"] for t in trials]
        measurements.append(dict(rows=trials[0]["rows"], seconds=times, median_seconds=median(times)))
    return dict(input=source.name, block_size=10000, repeats=repeats, runs=measurements)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=ROOT/"data/HI-Small_Trans.csv.zip")
    p.add_argument("--sizes", nargs="+", type=int, default=[10000,100000,1000000])
    p.add_argument("--repeats", type=int, default=3)
    args = p.parse_args()
    if min(*args.sizes,args.repeats) < 1:
        p.error("Use positive sizes and repeat count")
    result = benchmark(args.input,args.sizes,args.repeats)
    (ROOT/"results/benchmark.json").write_text(json.dumps(result,indent=2)+"\n")
