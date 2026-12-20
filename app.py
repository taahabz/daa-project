"""Local RingTrace web application. Run with python app.py."""
import argparse
import json
import tempfile
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from types import SimpleNamespace
from urllib.parse import urlsplit

from analyzer import run_analysis

ROOT = Path(__file__).resolve().parent
BUSY = BoundedSemaphore(1)
PRESETS = {"demo":ROOT/"demo.csv", "ibm":ROOT/"data/HI-Small_Trans.csv.zip"}


def integer(payload, key, low, high):
    value = payload[key]
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key} must be an integer from {low} to {high}")
    return value


def execute(payload):
    if not isinstance(payload,dict):
        raise ValueError("Expected a JSON object")
    amount = Decimal(str(payload["max_amount"]))
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Use a positive amount")
    args = SimpleNamespace(limit=integer(payload,"limit",1,1000000),
                           block_size=integer(payload,"block_size",1,100000),
                           peers=integer(payload,"peers",2,1000), minutes=integer(payload,"minutes",1,10080),
                           max_amount=amount, cycle_cap=10000)
    dataset = payload["dataset"]
    with tempfile.TemporaryDirectory() as directory:
        if dataset == "upload":
            csv_text = payload.get("csv")
            if not isinstance(csv_text,str) or not csv_text.strip():
                raise ValueError("Choose an IBM-format CSV")
            args.input = Path(directory)/"uploaded.csv"
            args.input.write_text(csv_text,encoding="utf-8")
        elif dataset in PRESETS:
            args.input = PRESETS[dataset]
        else:
            raise ValueError("Unknown dataset")
        return run_analysis(args)


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data, mime="application/json"):
        if mime == "application/json":
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.reply(200,(ROOT/"index.html").read_bytes(),"text/html; charset=utf-8")
        elif path == "/demo.csv":
            self.reply(200,(ROOT/"demo.csv").read_bytes(),"text/csv")
        else:
            self.reply(404,{"error":"Unknown page"})

    def do_POST(self):
        if self.path != "/api/analyze":
            return self.reply(404,{"error":"Unknown endpoint"})
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.headers.get("Host",""):
            return self.reply(403,{"error":"Open the local RingTrace app"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415,{"error":"Use JSON"})
        if not BUSY.acquire(blocking=False):
            return self.reply(409,{"error":"An analysis is already running"})
        try:
            length = int(self.headers.get("Content-Length","0"))
            if not 0 < length <= 8*1024*1024:
                return self.reply(413,{"error":"Request exceeds the 8 MiB limit"})
            result = execute(json.loads(self.rfile.read(length)))
            self.reply(200,result)
        except FileNotFoundError:
            self.reply(400,{"error":"Dataset unavailable. Use the demo or see README for the IBM download."})
        except (ValueError, KeyError, ArithmeticError, TypeError, AttributeError) as err:
            self.reply(400,{"error":str(err)})
        finally:
            BUSY.release()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8765)
    port = p.parse_args().port
    server = ThreadingHTTPServer(("127.0.0.1",port),Handler)
    print(f"RingTrace is running at http://127.0.0.1:{server.server_port}",flush=True)
    server.serve_forever()
