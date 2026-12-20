# LaunderLens

Graph algorithms for detecting money-laundering rings. Design and Analysis of Algorithms course project.

Bank transfers become a time-stamped directed graph. We search it for laundering shapes (loops, fan-in, fan-out, scatter-gather) and test one claim:

> Requiring money to move **forward in time** around a loop finds laundering more precisely, and with less work, than looking for loops alone.

## Status

Phase 1 done: all algorithms are built in `launderlens/` and match brute force on 1,000 random graphs. No dataset results yet. Progress is tracked in [docs/PLAN.md](docs/PLAN.md).

## Documents

| File | Read it for |
|---|---|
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
| A6 | Brute force | Correctness check on tiny graphs |

## Run the tests

```powershell
python -m pip install -r requirements.txt
```

```powershell
python -m pytest
```

## Dataset

IBM's synthetic AML data on Kaggle: `ealtman2019/ibm-transactions-for-anti-money-laundering-aml`. Put these four files in `data/raw/`:

- `HI-Small_Trans.csv`
- `HI-Small_Patterns.txt`
- `LI-Small_Trans.csv`
- `LI-Small_Patterns.txt`
