# LaunderLens

Graph algorithms for detecting money-laundering rings. Design and Analysis of Algorithms (CS-251) course project by Muhammad Tuaha, Muhammad Taaha Bin Zaheer and Muhammad Hamza Faisal.

Bank transfers become a time-stamped directed graph. We search it for laundering shapes (loops, fan-in, fan-out, scatter-gather) and test one claim:

> Requiring money to move **forward in time** around a loop finds laundering more precisely, and with less work, than looking for loops alone.

## Results in brief

On IBM's HI-Small file (5,078,345 transfers, 0.1% laundering):

- **Temporal cycles double precision** over plain cycles (9.2% against 4.6%) and catch 49 of 54 labelled loops. Most of that gain comes from the 96-hour window; time order adds a little.
- **Joining fan-outs to fan-ins is the most precise detector**, at 78%. On the separate LI-Small file, with the same settings, it reached 62%.
- **The SCC filter removes 95% of accounts** in about a second. Without it, the temporal search did not finish in 10 minutes; with it, 11 to 15 seconds.
- **Loops-first search takes 1.5 seconds** and flags the same transfers.

The data is synthetic, and the settings were tuned on HI-Small. See the [paper](paper/LaunderLens.pdf) for the full results and limits.

## Limitations

- **The data is synthetic.** IBM's generator plants the same shapes these detectors look for, so the scores show what the methods can do, not real-world rates.
- **HI-Small was used for both tuning and scoring**, so its scores are optimistic. LI-Small, scored with the same settings, is the fairer test: there A4 reaches 3.4% precision and the joins 62%.
- **Most cycle flags are still false alarms.** Even with time order, about nine of ten transfers flagged by A4 are not labelled as laundering. Doubling precision matters at 0.1% laundering, but cycles alone are not enough.
- **The last eight days of HI-Small are unusual.** They hold about 1,100 transfers, more than half of them laundering. Leaving them out lowers precision slightly (A4 to 8.2%, joins to 72%) and keeps the order of the methods.
- **Amounts are not used.** A loop that returns almost all of its money looks the same as one that returns a fraction of it.

## What is here

| Folder or file | Contents |
|---|---|
| [paper/LaunderLens.pdf](paper/LaunderLens.pdf) | The research paper, with its LaTeX source beside it |
| `launderlens/` | The algorithms, written from scratch |
| `app.py`, `dashboard/` | The dashboard and its live analysis |
| `experiments/` | Scripts that produce every result, chart and table |
| `results/` | The measured results |
| `tests/` | Checks against brute force and NetworkX |
| `examples/` | A 16-transfer teaching example |

## Algorithms

| # | Algorithm | Role |
|---|---|---|
| A1 | Tarjan's SCC | Pre-filter for the cycle searches |
| A2 | Johnson's simple cycles | Exact baseline |
| A3 | Hop-bounded DFS | Structural baseline |
| A3w | A3 plus the time window, without time order | Control we added: separates the effect of the window from the effect of order |
| A4 | Temporal cycle search | **Proposed method** |
| A5 | Sliding-window fan-in / fan-out, plus joins | Smurfing detector |
| A7 | Loops-first temporal search | Same answer as A4, about 10 times faster at full size |
| A6 | Brute force | Correctness check on tiny graphs |

## Complexity

Worst-case costs, as in Table I of the paper. All searches are iterative, without recursion.

| # | Algorithm | Time | Extra space |
|---|---|---|---|
| A1 | Tarjan's SCC filter | O(n + m) | O(n) |
| A2 | Johnson | O((n + m)(C + 1)) | O(n + m) |
| A3 | Hop-bounded DFS | O(n · d^L) | O(L) |
| A3w | A3 + window (control) | O(m · D_w^(L−1)) | O(L) |
| A4 | Temporal search | O(m · d_w^(L−1) · log d) | O(L) |
| A5 | Fan sweep | O(m log m) | O(m) |
| A6 | Brute force (tests only) | O(n!) | O(n) |
| A7 | Loops-first temporal | A3 + Σ O(s·ℓ·log s + T) | O(m + loops) |

- n accounts, m transfers, C simple cycles, L the hop limit.
- d is the most transfers leaving one account.
- d_w and D_w are the most transfers that can extend a path within the window: d_w counts only later transfers, D_w counts all of them. Requiring time order (A4) shrinks the branching from D_w to d_w, which is why A4 finishes where A3w does not.
- For each loop in A7, ℓ is its number of hops, s the transfers along it and T the transfers marked, with repeats.
- Space excludes the graph and the output. A5's joins cost extra, depending on the partners of the flagged accounts.

Measured growth on HI-Small (slope of log time against log transfers): A7 with SCC 0.89, A2 0.94, A4 with SCC 1.16, A3 1.18, A4 alone 1.34.

## Run the tests

```powershell
python -m pip install -r requirements.txt
```

```powershell
python -m pytest
```

## Run the experiments

The stages and their order are listed at the top of `experiments/run.py`. For example:

```powershell
python experiments/run.py check HI-Small
```

Then build the tables, charts and dashboard data:

```powershell
python experiments/report.py HI-Small
```

To try everything without the dataset, run `python experiments/make_mock.py` and use `MOCK` as the dataset name. Mock numbers are not results.

## Dashboard

```powershell
python app.py
```

Then open http://127.0.0.1:8765. The live analysis runs the detectors on a teaching example, on HI-Small, or on a CSV you upload; nothing leaves your computer. Without the server, open `dashboard/index.html` directly: everything except live analysis works offline.

## How to demo

A five-minute run through the dashboard, needing only this repository:

1. Run `python app.py` and open http://127.0.0.1:8765.
2. **Search replay:** press *Play*. The same small graph is searched twice. A3 accepts any loop; A4 follows money only after it has arrived, so it skips the loop that runs backwards in time.
3. **Live analysis:** choose *Teaching example (16 transfers)*, leave the defaults (5 for fan size) and press *Run analysis*. A3 flags 6 transfers, of which only 3 are laundering; A7 flags just those 3; the joins catch all 10 scatter-gather transfers. The next section explains why.
4. **Flagged rings:** step through a ring with *Next transfer* to show money moving forward in time.
5. **Runtime as the graph grows:** point out the lines that end early. Those searches did not finish at the next size, while A7 with the SCC filter handles all 5 million transfers in 1.5 seconds.
6. **Detection quality** and **Attempts caught, by pattern:** the precision gain from time order, and the joins as the most precise detector.

If HI-Small is in `data/raw/`, step 3 can also run on it. Keep *First transfers* at 1,000,000 or fewer.

## Teaching example

[examples/demo_Trans.csv](examples/demo_Trans.csv) has 16 transfers in IBM's format and shows the main idea at a glance:

| Accounts | Transfers | Labelled | What it shows |
|---|---|---|---|
| A → B → C → A | 08:00, 08:07, 08:12 | Laundering | A loop in time order |
| D → E → F → D | 09:00, 09:20, then F → D at 09:10 | Not laundering | A loop whose last step comes *before* the one it should follow, so money cannot have gone round it |
| H → I, J, K, L, M → N | H pays five accounts in 9 minutes; all five pay N within the next hour and a half | Laundering | Scatter-gather (smurfing) |

With 5 peers, 12 hops and a 96-hour window, the detectors give:

| Detector | Flagged | Laundering | Why |
|---|---|---|---|
| A3 Structural | 6 | 3 | Finds both loops, because it ignores time |
| A7 Temporal | 3 | 3 | Keeps only the loop in time order |
| A5 joins | 10 | 10 | Joins H's fan-out to N's fan-in |

The test suite checks these exact numbers.

## Paper

`experiments/paper_figures.py` rebuilds the charts and tables from `results/`. Compile `paper/main.tex` with any LaTeX distribution, for example:

```powershell
tectonic paper/main.tex
```

## Dataset

IBM's synthetic AML data on Kaggle: `ealtman2019/ibm-transactions-for-anti-money-laundering-aml`. Put these four files in `data/raw/`:

- `HI-Small_Trans.csv`
- `HI-Small_Patterns.txt`
- `LI-Small_Trans.csv`
- `LI-Small_Patterns.txt`
