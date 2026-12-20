# Experiments

## 1. Check the data first

Answer these before choosing parameters. Any of them could change the plan.

| Check | Why it matters |
|---|---|
| Row, account and laundering counts | Confirms we have the files the proposal describes |
| Time range, and transactions and laundering rate **per day** | An uneven tail would distort both slices and accuracy |
| Timestamp resolution, and how many cycle attempts contain ties | Decides strict or non-strict A4 |
| Length and duration of the labelled cycle attempts | Cycles longer than L, or slower than w, cannot be caught |
| Share of laundering transactions that appear in the patterns file | Those in no pattern limit the recall any detector here can reach |
| Number of attempts per type | A catch rate over a few attempts needs its count beside it |
| Self-transfers and the busiest accounts | Affects the graph size and the risk of blow-up |
| Size of the largest SCC | Shows how much A1 can save |

**Answers for HI-Small** (`results/HI-Small/check.json`): counts match the proposal and every patterns-file row was matched. Labelled cycles have 2-12 hops, last up to 96 hours and have no tied times, so strict order stays. The SCC filter leaves about 5% of accounts. Days 11-18 hold only about 1,100 transfers, over half of them laundering.

## 2. Metrics

- **Precision:** flagged laundering transactions / all flagged transactions.
- **Recall:** flagged laundering transactions / all laundering transactions. Also report recall over pattern-file transactions only.
- **F1:** harmonic mean of precision and recall.
- **Attempt catch rate:** attempts with at least 50% of their transactions flagged / all attempts, per pattern type, with counts.
- **Cost:** wall time, edges explored, peak memory.

**A4 cannot beat A3 on recall** at the same L, because everything A4 flags, A3 flags too. The honest question is how much precision is gained for how much recall lost, shown on a precision-recall chart.

The detectors return sets, not scores, so each point on that chart is one parameter setting (L, w or k), not a threshold.

## 3. Experiments

### Experiment 1: accuracy (RQ1, RQ4)
A3, A3w, A4, A5 and A4 + A5 on all of HI-Small. Compare the cycle methods at the same L: the largest at which A3 finishes. Report A4 at higher L separately. Then run LI-Small once with the frozen settings.

### Experiment 2: scaling (RQ2)
A2, A3, A4 and A4 + SCC on the first 10k, 50k, 100k, 500k, 1M and 5M transactions by time, with the same L and w.

**These slices measure cost only, not accuracy.** HI-Small has about 5M transactions; if it covers roughly 10 days, 10k of them span about half an hour, too short to contain most laundering attempts. Report each slice's time span.

### Experiment 3: ablations (RQ3)
- SCC filter on and off: accounts and edges removed, time saved *including the filter's own time*, cycles lost (should be 0).
- L from 2 to 12 and w from 1 hour to 7 days; the exact grid is in `experiments/config.json`.

**Shortcut:** for accuracy, run A4 once per window at the largest L that finishes. Every smaller L is then a filter on that output. Only the runtime sweep needs separate runs.

## 4. Measurement rules

- Timing starts with the graph in memory. SCC time counts towards "A4 + SCC".
- Three runs, report the median. Nothing else heavy running.
- **Memory is measured in a separate run.** `tracemalloc` slows Python, so it must never be on during timing.
- Budget: 10 minutes per run. After a DNF, do not repeat it and skip larger sizes for that method, marking them DNF (not attempted).
- The edge counter adds the same small cost to every method, so it stays on.
- Each result file stores parameters, dataset, time, edges explored, finished or not, and Python version.

Upper limit for Experiment 2: 6 sizes × 4 methods × 3 runs × 10 min = 12 hours. The DNF rule and small sizes should bring it well under.

## 5. Hypotheses

| | Claim | Supported if | Verdict |
|---|---|---|---|
| H1 | Time order raises precision | A4 precision > A3w > A3 at the same L | Supported, but the window does most of it |
| H2 | A4 scales far beyond Johnson | A2 DNFs at a size A4 finishes | Only with the SCC filter; A3 is faster |
| H3 | The SCC filter is safe and useful | 0 cycles lost; most accounts removed | Supported |
| H4 | Cycle methods miss fan shapes | Low A4 catch rate on fan-in / fan-out, higher for A5 | Mostly supported |

## 6. Results

The filled tables are generated into `results/<dataset>/tables.md` by `experiments/report.py`. The blank ones below show the planned layout only.

**R1. Detection on HI-Small** (L = __, w = __, k = __)

| Method | Precision | Recall | F1 | Cycles found | Time (s) |
|---|---|---|---|---|---|
| A3 Structural | | | | | |
| A3w Window only | | | | | |
| A4 Temporal | | | | | |
| A5 Fan-in/out | | | | n/a | |
| A4 + A5 | | | | | |

**R2. Scaling** (median seconds, or DNF)

| Edges | A2 Johnson | A3 Bounded | A4 Temporal | A4 + SCC |
|---|---|---|---|---|
| 10,000 | | | | |
| 50,000 | | | | |
| 100,000 | | | | |
| 500,000 | | | | |
| 1,000,000 | | | | |
| 5,000,000 | | | | |

**R3. Attempts caught, per pattern** (caught / total)

| Pattern | A3 | A4 | A5 | A4 + A5 |
|---|---|---|---|---|
| Cycle | | | | |
| Fan-out | | | | |
| Fan-in | | | | |
| Scatter-gather | | | | |
| Gather-scatter | | | | |
| Bipartite | | | | |
| Stack | | | | |
| Random | | | | |
