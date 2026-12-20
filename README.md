# RingTrace — Finding time-ordered money flows

RingTrace tests whether transaction timestamps help an analyst distinguish account cycles from plausible money flows. Its input is a labelled IBM transaction CSV or a ZIP containing one such CSV. It produces a standalone HTML report with expandable ring traces, example transfers, performance timings and transaction-level precision and recall. The JSON file beside each report contains the same measurements.

## Open a result

- [All 5,078,345 records in 10,000-record blocks](results/full/index.html)
- [First million records analyzed as a single graph](results/1m-whole/index.html)

## Reproduce the experiments

From this directory, using Python 3.12:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --output results/full
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --limit 1000000 --block-size 1000000 --output results/1m-whole
```

The dataset is already in the local data directory. For a fresh checkout, obtain HI-Small_Trans.csv from [IBM's dataset listing](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml), or download the same named archive used here:

```sh
mkdir -p data
curl -fL 'https://huggingface.co/datasets/eexzzm/IBM-Transactions-for-Anti-Money-Laundering-HI-Small-Trans/resolve/6412f57/HI-Small_Trans.csv.zip?download=true' -o data/HI-Small_Trans.csv.zip
```

## How detection works

Each graph vertex is a (bank, account) pair. Each directed edge indexes all transfer rows between those endpoints. Self-transfers are excluded from the detectors but their labels count in the evaluation denominator.

1. **Tarjan SCC** finds strongly connected components in O(V + E) time and O(V) auxiliary space. Any multi-account cycle must lie within one component. The implementation uses an explicit stack.
2. **Johnson enumeration** lists the elementary account cycles inside each nontrivial component using NetworkX. Its enumeration bound is O((V + E)(C + 1)) for C cycles. Expanding each cycle to its transaction rows adds work beyond that bound. The cap stops an oversized experiment with an error so incomplete cycle counts cannot appear as a completed result.
3. **Temporal cycle filtering** tries each possible first edge of a ring. For a given rotation, an earliest-arrival pass finds the earliest feasible prefix, and a reverse pass finds the latest feasible suffix. A transfer can belong to a complete traversal exactly when it falls strictly between the prefix and suffix times at its position. This flags all qualifying parallel transfers while avoiding a Cartesian product of events. For length k and at most m events on an edge, the work per account cycle is O(k² log(m+1) + T), where T counts event entries traversed while collecting hits across rotations. The IBM timestamps have minute precision. Ties cannot establish order.
4. **Fan-in and fan-out** use sorted events and a sliding window per account, direction and currency. Defaults flag windows containing at least five distinct counterparties making positive transfers of at most 1,000 native currency units in 60 minutes. Incoming amounts use the received currency and outgoing amounts use the paid currency. Sorting costs O(N log N), scanning O(N). These are configurable experimental thresholds. The amounts have different economic values across currencies.

## Interpretation

Evaluation uses the IBM row label only after detection. A transaction counts once per detector regardless of how many patterns contain it. The combined detector takes the union of temporal rings and both fan rules. Undefined precision or recall appears as null in JSON.

Every temporal-cycle flag is also a static-cycle flag under identical boundaries. Temporal filtering can remove false positives, but it also drops true positives. Compare both counts alongside precision and recall. A ring records ordered transfers among accounts. The data does not establish that the same funds moved through every leg.

The full-file experiment streams disjoint blocks in source-file order. A pattern can be found only when its required rows share a block. The block size controls memory and changes what can be discovered. A single graph over the first million rows provides a second experiment without boundaries inside that prefix. Timings measure one local run and include CSV parsing in elapsed time. Fixed-size block throughput does not measure the cost of enumerating a single graph of five million transfers. IBM's synthetic labels support algorithm comparison, while performance on Pakistani bank records remains unmeasured. [IBM data documentation](https://github.com/IBM-Labs/AML-Data)

## Investigation dashboard

Open [index.html](index.html) directly for the offline explorer, detector comparisons and measured benchmarks. To run new analyses, start the local app from this directory:

```sh
.venv/bin/python app.py
```

Open http://127.0.0.1:8765. Select a ring and step through its transfers. The explorer contains up to ten example rings per run. Use Run analysis to select IBM HI-Small, upload a labelled IBM-format CSV, or experiment with the 16-row teaching fixture. The local service processes one job at a time. Session results can be exported as JSON. The CLI supports larger jobs and writes persistent reports.

Read [the project report](REPORT.md) for the research question, correctness arguments, block-size comparison and demonstration sequence. To refresh measured timings and rebuild the offline dashboard after changing a detector, run:

```sh
.venv/bin/python analyzer.py demo.csv --output results/demo
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --limit 10000 --output results/10k
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --limit 100000 --output results/100k
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --limit 100000 --block-size 100000 --output results/100k-whole
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --limit 1000000 --output results/1m-blocks
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --limit 1000000 --block-size 1000000 --output results/1m-whole
.venv/bin/python analyzer.py data/HI-Small_Trans.csv.zip --output results/full
.venv/bin/python benchmark.py
.venv/bin/python build.py
```

A print-ready [PDF report](RingTrace-report.pdf) is included. The interactive dashboard, print report, teaching CSV and saved benchmark results work without fetching the IBM dataset. Live analysis of the IBM records requires the local archive.
