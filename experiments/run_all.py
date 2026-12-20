"""Run every remaining stage, one at a time, skipping finished ones.

    python experiments/run_all.py

Safe to stop and start again. Logs go to results/logs/.
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "experiments/config.json").read_text())
STAGES = [("tune", "HI-Small"), ("accuracy", "HI-Small"), ("scaling", "HI-Small"),
          ("ablation", "HI-Small"), ("check", "LI-Small"), ("accuracy", "LI-Small")]


def done(stage, name):
    p = ROOT / "results" / name / f"{stage}.json"
    # scaling keeps its own record of finished runs, so it is always called
    return stage != "scaling" and p.exists() and json.loads(p.read_text())["config"] == CONFIG


logs = ROOT / "results/logs"
logs.mkdir(parents=True, exist_ok=True)
for script, args in [("run.py", s) for s in STAGES] + [("report.py", ("LI-Small",)),
                                                      ("report.py", ("HI-Small",))]:
    label = " ".join((script, *args))
    if script == "run.py" and done(*args):
        print(f"{datetime.now():%H:%M:%S} already done: {label}", flush=True)
        continue
    print(f"{datetime.now():%H:%M:%S} {label}", flush=True)
    with open(logs / ("-".join((script[:-3], *args)) + ".log"), "a") as log:
        code = subprocess.run([sys.executable, "-u", str(ROOT / "experiments" / script), *args],
                              cwd=ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
    if code:
        sys.exit(f"FAILED: {label}. See results/logs/")
print(f"{datetime.now():%H:%M:%S} ALL STAGES FINISHED", flush=True)
