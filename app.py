"""Serve the dashboard with live analysis: python app.py, then open
http://127.0.0.1:8765. Local only; handles one analysis at a time."""
import argparse
import json
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from time import perf_counter

from launderlens.bounded import bounded_cycles, transfers_on
from launderlens.fan import fan_in, fan_out, gather_scatter, scatter_gather
from launderlens.load import load
from launderlens.loops_first import loops_first
from launderlens.scc import scc_filter
from launderlens.score import transaction_scores
from launderlens.temporal import temporal_cycles

ROOT = Path(__file__).resolve().parent
BUSY = BoundedSemaphore(1)
BUDGET = 60            # seconds per search
MAX_UPLOAD = 20 * 1024 * 1024
MAX_TRANSFERS = 1_000_000
## above this, the dashboard will be slow and may run out of memory


def whole(payload, key, low, high):
    value = payload.get(key)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key} must be a whole number from {low} to {high}")
    return value


def analyse(d, limit, L, hours, k):
    """Run the filter and every detector on the first `limit` transfers by time."""
    w = hours * 60
    g, span = d.first(limit)
    label = d.label[sorted(g.eid)]
    position = {e: i for i, e in enumerate(sorted(g.eid))}
    rows = []

    def record(name, fn):
        begin = perf_counter()
        flagged = fn()
        s = transaction_scores({position[e] for e in flagged}, label, [])
        rows.append({"name": name, "seconds": perf_counter() - begin,
                     **{x: s[x] for x in ("flagged", "true_positives", "precision", "recall")}})

    def finished(res):
        if not res.finished:
            raise ValueError("A search passed its time limit. Use fewer transfers or hops.")
        return res

    begin = perf_counter()
    f = scc_filter(g)
    scc_seconds = perf_counter() - begin
    record("A3 Structural", lambda: transfers_on(f, finished(bounded_cycles(f, L, BUDGET)).cycles))
    cycles = finished(temporal_cycles(f, L, w, budget=BUDGET)).cycles
    record("A7 Temporal", lambda: finished(loops_first(f, L, w, BUDGET)).flagged)

    def joins():
        outs, ins = fan_out(g, w, k), fan_in(g, w, k)
        return {e for x in scatter_gather(g, outs, w) for e in x[3]} | {
            e for x in gather_scatter(ins, outs, w) for e in x[1]}

    record("A5 joins", joins)
    rings = [{"laundering": bool(d.label[list(c)].all()), "transfers": [
        {"from": str(d.accounts[d.src[e]]), "to": str(d.accounts[d.dst[e]]),
         "minute": int(d.time[e]), "amount": float(d.amount[e]),
         "currency": str(d.currencies[d.currency[e]])} for e in c]}
        for c in sorted(cycles, key=lambda c: (not d.label[list(c)].all(), -len(c), c))[:24]]
    return {"start": d.start, "transfers": g.m, "accounts": g.n, "hours": span / 60,
            "accounts_kept": len(set(f.src)), "scc_seconds": scc_seconds,
            "cycles": len(cycles), "methods": rows, "rings": rings}


def execute(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object")
    settings = (whole(payload, "limit", 1, MAX_TRANSFERS), whole(payload, "hops", 2, 12),
                whole(payload, "hours", 1, 168), whole(payload, "peers", 2, 1000))
    source = payload.get("dataset")
    if source == "ibm":
        if not (ROOT / "data/raw/HI-Small_Trans.csv").exists():
            raise ValueError("HI-Small is not in data/raw. See the README for the download.")
        return analyse(load(ROOT / "data/raw", "HI-Small"), *settings)
    if source == "demo":
        text = (ROOT / "examples/demo_Trans.csv").read_text(encoding="utf-8")
    elif source == "upload" and isinstance(payload.get("csv"), str) and payload["csv"].strip():
        text = payload["csv"]
    else:
        raise ValueError("Choose a dataset, or a CSV file in IBM's format")
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "upload_Trans.csv").write_text(text, encoding="utf-8")
        try:
            d = load(folder, "upload", cache=False)
        except (ValueError, TypeError, IndexError) as err:
            raise ValueError("This file is not in IBM's transaction format") from err
        return analyse(d, *settings)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=str(ROOT / "dashboard"))

    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        origin = self.headers.get("Origin")
        if self.path != "/api/analyse":
            return self.reply(404, {"error": "Unknown address"})
        if origin and origin != "http://" + self.headers.get("Host", ""):
            return self.reply(403, {"error": "Open the local dashboard"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Use JSON"})
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 < size <= MAX_UPLOAD:
            return self.reply(413, {"error": "The file is over the 20 MB limit"})
        payload = self.rfile.read(size)
        if not BUSY.acquire(blocking=False):
            return self.reply(409, {"error": "An analysis is already running"})
        try:
            self.reply(200, execute(json.loads(payload)))
        except ValueError as err:
            self.reply(400, {"error": str(err)})
        finally:
            BUSY.release()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8765)
    server = ThreadingHTTPServer(("127.0.0.1", ap.parse_args().port), Handler)
    print(f"LaunderLens is running at http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
