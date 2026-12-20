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

## Documents

| File | Read it for |
|---|---|
| [paper/LaunderLens.pdf](paper/LaunderLens.pdf) | The paper: method, proofs, results and limits |
| [docs/PLAN.md](docs/PLAN.md) | What we build, in what order, and what to cut if time runs short |
| [docs/DESIGN.md](docs/DESIGN.md) | Code layout, data structures, exact algorithm definitions |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | Dataset checks, experiments, metrics, results tables |
| [docs/PROPOSAL_FIXES.md](docs/PROPOSAL_FIXES.md) | Mistakes in the proposal to correct before submitting |
| [CLAUDE.md](CLAUDE.md) | Rules for AI-assisted work in this folder |

The original proposal is the `.docx` in this folder.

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
