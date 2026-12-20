"""Package the dashboard and measured experiments as one offline HTML file."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
results = ROOT/"results"
order = ["full","1m-whole","1m-blocks","100k-whole","100k","10k","demo"]
data = {key:json.loads((results/key/"metrics.json").read_text()) for key in order}
bundle = {"runs":data,"benchmark":json.loads((results/"benchmark.json").read_text())}
page = (ROOT/"web/dashboard.html").read_text()
page = page.replace("/*STYLE*/",(ROOT/"web/style.css").read_text())
page = page.replace("/*SCRIPT*/",(ROOT/"web/dashboard.js").read_text())
page = page.replace("/*DATA*/",json.dumps(bundle).replace("<",r"\u003c"))
(ROOT/"index.html").write_text(page,encoding="utf-8")
