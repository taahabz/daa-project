# Execution plan

**Team:** Muhammad Tuaha, Muhammad Taaha Bin Zaheer, Muhammad Hamza Faisal · **Deadline:** _fill in_

## Strategy

Get a thin version working end to end, then widen it. The project is submittable after Phase 4; the dashboard and extras improve it from there.

Two things can hold us up, so start them first:

1. **The dataset download**, which needs a Kaggle login. Phases 1 and 2 do not depend on it.
2. **Benchmark hours.** Runs must go one at a time, so start them as soon as Phase 2 passes and leave them overnight.

## Phases

### Phase 0: Setup
- [x] Download the four dataset files into `data/raw/` (names in the README)
- [x] `git init`, with a `.gitignore` covering `data/`
- [ ] Fill in the deadline above
- [ ] Check the course's required report format and whether a presentation is expected

### Phase 1: Algorithms and correctness (no dataset needed) - DONE
- [x] Graph structure
- [x] A6 brute force first, since everything else is checked against it
- [x] A1 Tarjan, A3 bounded DFS, A4 temporal search, A3w control
- [x] A2 Johnson
- [x] A5 fan-in / fan-out, then the scatter-gather and gather-scatter joins
- [x] Random-graph tests

**Done when** every algorithm matches brute force on at least 500 random graphs, including ones with parallel edges, self-loops and tied timestamps.

### Phase 2: Data
- [x] Loader: CSV to integer arrays, cached to disk
- [x] Patterns-file parser: each attempt, its type and its transactions
- [x] LI-Small (HI-Small is done): the dataset checks in [EXPERIMENTS.md](EXPERIMENTS.md#1-check-the-data-first)

**Done when** row counts match the source files, every pattern transaction is matched to a row, and the checks are written up.

### Phase 3: Experiments
- [x] Scoring code and benchmark runner (one result file per stage; scaling can resume)
- [x] Experiment 1: accuracy on HI-Small, then freeze L, w and k
- [x] Experiment 2: scaling
- [x] Experiment 3: SCC on/off and parameter sweeps
- [x] LI-Small, once, with frozen settings

**Done when** tables R1 and R2 are filled from `results/`, with DNFs marked.

### Phase 4: Charts and report
- [x] Log-log runtime chart, precision-recall chart, per-pattern catch-rate chart
- [x] Report: problem, algorithms, complexity, correctness, results, discussion, limits
- [x] Paper in IEEE format: `paper/LaunderLens.pdf`
- [x] Verdict on H1-H4, including any that turn out false
- [ ] Apply [PROPOSAL_FIXES.md](PROPOSAL_FIXES.md) to the proposal text

**Done when** the report could be submitted as it stands.

### Phase 5: Dashboard
- [x] Ring viewer: accounts, transfers, amounts, times
- [x] Step-by-step replay of A4 on a small example, beside A3 on the same graph
- [x] Benchmark charts
- [x] Live analysis on chosen or uploaded data
- [x] Switch from mock to real results

**Done when** it runs offline on the presentation laptop.

### Phase 6: Defense
- [ ] Choose the demo ring: caught by A4, buried among A3's results
- [ ] Everyone can trace A4 by hand and explain each complexity bound
- [ ] Rehearse, with screenshots as a backup

## What can run in parallel

- The dataset download alongside Phase 1.
- The dashboard, using made-up example data, alongside Phase 3.
- The report's problem, algorithm and complexity sections any time after Phase 1.

## If time runs short, cut in this order

1. HI-Medium (already a stretch goal)
2. Gather-scatter and scatter-gather joins; keep plain fan-in / fan-out
3. Dashboard replay; keep the ring viewer
4. The 50k and 500k scaling sizes
5. LI-Small, stating in the report that results were not validated on a second file

**Never cut:** brute-force tests, A3 vs A4, the scaling chart, the complexity analysis.

## Risks

| Risk | Response |
|---|---|
| Python too slow on 5M edges | Tested on synthetic graphs, see below. If real data is much worse, lower L or w and report the limit |
| Busy accounts (hubs) make A3 explode | Expected. Record DNF; compare A3 and A4 at the largest L where both finish |
| A4 is not more precise than A3 | Report it. A3w shows whether the window or the order is responsible |
| Few laundering cycles in the data | Count them in Phase 2. Report counts next to percentages |
| RAM: 16 GB total, about 4.4 GB free when checked | Integer arrays, no per-edge objects; close other apps before large runs |

### Speed check already done

A throwaway pure-Python A4 on **synthetic** random graphs (5M edges, 515k accounts, 10 days):

| Graph | L | Window | Result |
|---|---|---|---|
| Uniform | 4 | 72 h | Finished in 44 s |
| Uniform | 6 | 72 h | 73% of start edges done when stopped at 60 s |
| Skewed, busiest sender 10,598 transfers | 4 | 24 h | Finished in 14 s |
| Skewed, same | 6 | 72 h | 77% of start edges done when stopped at 60 s |

So pure Python is workable. These are feasibility numbers, **not project results**: real data has different hubs and bursts.
