# LaunderLens: Graph Algorithms for Detecting Money-Laundering Rings

Design and Analysis of Algorithms, course project report (draft)

## 1. Problem

Launderers hide the origin of money by moving it through many accounts. Some schemes send it round a loop so that it returns looking clean. Others split it among many accounts and collect it again. Each transfer looks ordinary; the shape they form together does not.

We model transfers as a directed graph that records time and search it for these shapes. The central claim is that requiring money to move **forward in time** around a loop finds laundering more precisely, and with less work, than looking for loops alone.

We ask four questions:

1. **Accuracy.** Does requiring time order raise precision, and how much recall does it cost?
2. **Scalability.** How do exact, hop-bounded and temporal cycle search scale up to 5 million transfers?
3. **Pruning.** How much work does a strongly-connected-components filter save, and does it ever lose a cycle?
4. **Coverage.** Which laundering patterns do cycle methods catch, and which need a fan-in / fan-out detector?

## 2. Model

The data is a directed temporal multigraph G = (V, E). Each account is a vertex. Each transfer is an edge (u, v, t). Parallel edges are kept.

Notation: n accounts, m transfers, C cycles, L the maximum number of hops, w the time window, d the maximum out-degree, and dω the largest number of transfers leaving one account within a window.

- A **simple cycle** visits no account twice and returns to its start.
- A **temporal cycle** is a simple cycle whose transfer times strictly increase from its first transfer to its last, with all of them inside a window of length w.
- A **fan-out** is an account paying at least k distinct accounts within w. A **fan-in** is the reverse.
- **Scatter-gather** is a fan-out whose receivers later pay one common account. **Gather-scatter** is a fan-in followed by a fan-out at the same account.

**Why bounds are needed.** A graph can have exponentially many simple cycles, so listing them all takes at least Ω(C) time. Deciding whether a cycle of exactly k hops exists is NP-complete for general k, because k = n is the Hamiltonian cycle problem. Practical detectors therefore limit L and w.

## 3. Algorithms

| | Algorithm | Role | Time | Extra space |
|---|---|---|---|---|
| A1 | Tarjan's SCC | Filter before cycle search | O(n + m) | O(n) |
| A2 | Johnson | Baseline: every simple cycle | O((n + m)(C + 1)) | O(n + m) |
| A3 | Hop-bounded DFS | Baseline: cycles up to L hops, ignoring time | O(n · d^L) worst case | O(L) |
| A3w | Windowed DFS | Control: window but no order | O(m · Dω^(L-1)) worst case | O(L) |
| A4 | Temporal cycle search | **Proposed** | O(m · dω^(L-1)) worst case | O(L) |
| A5 | Sliding-window fan detector | Splitting and gathering | O(m log m) sort, O(m) sweep | O(m) |
| A6 | Brute force | Correctness check, tiny graphs | O(n!) | O(n) |
| A7 | Loops-first temporal | **Faster route to A4's answer** | A3, plus O(s · k · log s + T) per loop | O(m + loops) |

For A7, k is the loop's hops, s the number of transfers along it, and T the transfers it marks, counting repeats. Space excludes the graph, O(n + m), and the output. Dω for A3w counts transfers anywhere in the window, not only later ones. The A4 bound omits a log d factor for the binary search at each extension. A5's joins cost extra, depending on how many transfers the flagged accounts' partners make.

**A1.** One depth-first pass finds groups of accounts that can all reach each other. We keep a transfer only if both ends are in the same group.

**A2.** For each start vertex, Johnson's algorithm searches only within its component and marks vertices *blocked* when they cannot currently lead back to the start. This avoids repeating dead ends and gives a cost proportional to the number of cycles.

**A3.** A depth-first search from each account, visiting only higher-numbered accounts so each loop is found once. It returns loops of accounts. With no times to choose by, it flags every transfer between consecutive accounts.

**A4.** Starting from each transfer, the path is extended only along transfers that are later than the last one and inside the window:

```
for each transfer (s, v, t0):
    path = [s, v]
    extend(v, t0)

extend(v, t_last):
    for each transfer (v, x, t) with t_last < t <= t0 + w:
        if x == s:                                 report a cycle
        else if len(path) < L and x not in path:
            push x; extend(x, t); pop x
```

Each account's transfers are sorted by time, so the first valid one is found by binary search and the scan stops at the window's end. The code uses an explicit stack in place of recursion.

**A3w.** A4 differs from A3 in two ways: it has a window and an order. A3w has the window only, so comparing all three shows what each contributes.

**A5.** Two pointers sweep each account's transfers in time order while a hash map counts distinct partners in the window. It runs on the full graph, because an account that only splits money may be on no loop and the SCC filter would remove it.

**A7.** A4 repeats work when two accounts trade many times, because every transfer starts its own branch. A7 avoids this. It first lists account loops with A3, where repeated transfers count as one link. Then, for each loop and each possible first transfer, it goes round once taking the earliest usable transfer at every hop. If the trip fits in the window, it goes back round to find the latest usable transfer at every hop. Every transfer strictly between those two limits lies on a valid trip. The two-pass check comes from our teammate's RingTrace project; we added the window.

## 4. Correctness

**The SCC filter loses no cycle.** Any two accounts on a cycle can reach each other along it, so they share a component. Every transfer on the cycle therefore joins accounts in the same component and is kept.

**A4 reports only temporal cycles.** A path is extended only by a later transfer, inside the window, to an unvisited account. It is reported only when it returns to its start.

**A4 misses none.** Take any temporal cycle of at most L hops, with transfers e₁, ..., eₖ in time order. The search starts once from e₁. Suppose it has followed e₁, ..., eᵢ. Then eᵢ₊₁ leaves the current account, is later than eᵢ, lies in the window, and leads to an unvisited account or back to the start. So it is followed too. By induction the whole cycle is found.

**A4 repeats none.** Times strictly increase, so the earliest transfer is unique, and only a search starting there can produce the cycle in order.

**A7 flags the same transfers as A4.** Fix a loop and its first transfer. Taking the earliest usable transfer at each hop arrives no later than any other choice (by induction), so it gives the earliest possible time of reaching each account. The backward pass gives the latest possible time of leaving it. A transfer strictly between the two can be joined to both halves, and one outside them cannot. Doing this for every loop of at most L hops and every first transfer covers every temporal cycle. The flags were identical to brute force on the 1,000 random graphs and to A4 on both datasets.

**Testing.** Every algorithm was compared with brute force on 1,000 random graphs of up to 6 accounts, including parallel transfers, self-transfers and tied times, each with and without the filter. Johnson's algorithm and A3 were also compared with the NetworkX library on 40 graphs of 25 accounts. All agreed. To check the tests themselves, we planted seven bugs one at a time; all were detected. The scatter-gather and gather-scatter joins were tested only on hand-made cases.

## 5. Data

We use IBM's synthetic AML data (Altman et al., 2023). HI-Small is used for tuning and the main results. LI-Small is kept for a single run with unchanged settings.

| HI-Small | |
|---|---|
| Accounts | 515,088 |
| Transfers | 5,078,345 |
| Laundering transfers | 5,177 (0.10%) |
| Listed in the patterns file | 3,209 (62% of laundering) |
| Self-transfers | 591,212 |
| Most transfers sent by one account | 168,672 |

Five facts shape the experiments:

- **Recall has a ceiling.** 38% of laundering transfers belong to no listed pattern, so a shape detector has no particular reason to find them. We also report recall over listed transfers only.
- **Cycles are longer and slower than first assumed.** The 54 labelled cycles have 2 to 12 hops and last up to 96 hours. Within 72 hours, at most 25 of them could be caught.
- **Five of the 54 labelled cycles do not run forward in time**, so no temporal search can catch them. No labelled cycle has tied timestamps, so the strict rule costs nothing there.
- **Row order gives the answer away.** The file is not sorted by time, and each laundering attempt's transfers sit almost next to each other. All 327 attempts with two or more transfers fall inside a single 10,000-row block of the raw file; after sorting by time, only 3 do. Any method that cuts the raw file into blocks gets inflated scores (see `docs/COMPARISON.md`). We sort by time and search one graph.
- **The data has an artificial tail.** Days 1-10 hold almost everything. The last 8 days hold about 1,100 transfers, more than half of them laundering. Scores include this tail.

## 6. Method

**Settings.** L, w and k were chosen on HI-Small by best F1 from the grid in `experiments/config.json`, separately for A4, A5 and A5's joins, then frozen. The grid's upper limits were set after looking at HI-Small's labelled patterns. The LI-Small patterns file was summarised while the tools were being built, before its one scored run; no setting was taken from it.

**Metrics.** Precision, recall and F1 over transfers. An attempt counts as caught when at least half its transfers are flagged.

**Timing.** Median of three runs, with the graph already in memory, a 10-minute budget, and one process at a time on an ordinary Windows 11 laptop. Runs over budget, over 5 million cycles, or over 30 million stored hops are marked DNF and never scored. After a DNF, larger sizes are not attempted. Memory is measured separately.

**Scaling slices** are the first m transfers by time. They measure cost only: short slices cut through laundering attempts.

**Nesting.** At the same L and w, everything A4 flags is flagged by A3w, and everything A3w flags is flagged by A3. A4 can therefore never have higher recall than A3 at equal L.

## 7. Results

Full tables are in `results/HI-Small/tables.md` and `results/LI-Small/tables.md`. The chosen settings were L = 12, w = 96 hours and k = 10.

### 7.1 Accuracy

| Method | HI-Small precision | HI-Small recall | HI-Small F1 | LI-Small precision | LI-Small recall | LI-Small F1 |
|---|---|---|---|---|---|---|
| A3 Structural | 4.59% | 14.85% | 0.070 | 2.21% | 10.52% | 0.037 |
| A3w Window only | 8.66% | 12.38% | 0.102 | 3.04% | 7.29% | 0.043 |
| **A4 Temporal** | **9.21%** | 11.42% | 0.102 | **3.43%** | 7.27% | 0.047 |
| A5 Fan-in/out | 0.34% | 45.76% | 0.007 | 0.16% | 42.30% | 0.003 |
| **A5 joins only** | **77.86%** | 13.66% | **0.232** | **61.88%** | 6.28% | **0.114** |
| A4 + A5 joins | 17.68% | 25.01% | 0.207 | 6.10% | 13.55% | 0.084 |

The A3w search did not finish. Its scores were derived exactly from A3's loops by checking which transfers can complete a loop within the window; tests confirm that this equals the search's own answer on 400 random graphs.

![Precision against recall](../results/HI-Small/precision_recall.png)

### 7.2 Patterns caught (HI-Small)

| Pattern | A3 | A4 | A5 | A5 joins | A4 + A5 joins |
|---|---|---|---|---|---|
| Cycle | 54 / 54 | 49 / 54 | 0 / 54 | 0 / 54 | 49 / 54 |
| Fan-in | 12 / 40 | 11 / 40 | 21 / 40 | 0 / 40 | 11 / 40 |
| Fan-out | 15 / 48 | 14 / 48 | 21 / 48 | 0 / 48 | 14 / 48 |
| Scatter-gather | 14 / 44 | 14 / 44 | 19 / 44 | 15 / 44 | 29 / 44 |
| Gather-scatter | 18 / 51 | 17 / 51 | 29 / 51 | 14 / 51 | 31 / 51 |
| Bipartite | 22 / 49 | 18 / 49 | 1 / 49 | 0 / 49 | 18 / 49 |
| Random | 16 / 41 | 16 / 41 | 1 / 41 | 0 / 41 | 16 / 41 |
| Stack | 14 / 43 | 14 / 43 | 0 / 43 | 0 / 43 | 14 / 43 |

![Attempts caught by pattern](../results/HI-Small/catch_rate.png)

### 7.3 Scaling (median seconds)

| Transfers | A2 Johnson | A3 Structural | A4 Temporal | A4 + SCC | A7 + SCC |
|---|---|---|---|---|---|
| 10,000 | 0.01 | 0.004 | 0.003 | 0.007 | 0.007 |
| 50,000 | 0.10 | 0.02 | 0.01 | 0.03 | 0.03 |
| 100,000 | 0.14 | 0.04 | 0.02 | 0.06 | 0.09 |
| 500,000 | 0.65 | 0.16 | 0.22 | 0.26 | 0.29 |
| 1,000,000 | 1.08 | 0.65 | 1.50 | 0.44 | 0.76 |
| 5,000,000 | DNF (memory) | 8.34 | DNF (time) | 15.37 | **1.48** |

A7 was timed later than the other methods, on the same machine with the same settings.

Johnson's algorithm stopped after about 3 seconds at 5 million transfers because it reached the memory limit of 30 million stored hops. It had found 12,804 cycles averaging more than 2,000 hops each.

![Runtime as the graph grows](../results/HI-Small/scaling.png)

### 7.4 The SCC filter (HI-Small)

| | Before | After |
|---|---|---|
| Accounts | 515,088 | 23,247 (4.5%) |
| Transfers | 5,078,345 | 221,352 (4.4%) |
| A4 search | not finished in 600 s | 11.4 s |

The filter itself took 1.1 s.

## 8. Discussion

**H1, time order raises precision: supported, but the window does most of the work.** A4 doubled A3's precision on HI-Small (9.2% against 4.6%) and raised it by about half on LI-Small. The control separates the two causes. On HI-Small the window alone raised precision from 4.59% to 8.66%; adding order raised it only to 9.21%, lost some recall, and left F1 unchanged. On LI-Small order helped a little more: precision rose from 3.04% to 3.43% with almost no recall lost. Our central claim, that order is the key, is therefore only weakly supported.

**H2, A4 scales far beyond Johnson: supported only with the filter.** Johnson and unfiltered A4 both failed at 5 million transfers; A4 with the filter took 15 s. A4 was **not** faster than plain A3, which took 8 s unfiltered. A3 merges repeated transfers between two accounts into one link, while A4 must consider each one. One account sends 168,672 transfers, which makes that expensive. The proposal expected time order to make the search faster than the structural one. On this data it did not.

**Finding loops first fixes the slowdown.** A7 gives the same flags as A4 in 1.5 s at 5 million transfers, about ten times faster than A4 with the filter. The lesson is to separate the two questions: which accounts form a loop, and whether the times fit. It depends on the filtered graph having few loops (12,885 here). On a graph with far more loops, A3 would be the bottleneck and A4's early time checks could win.

**H3, the SCC filter is safe and useful: supported.** It removed over 95% of accounts in about a second and turned a search that did not finish into one that took 11 s. We could not count lost cycles on the full graph, because the unfiltered search never finished. The proof in section 4 covers that case. In addition, both versions found 57 cycles at 1 million transfers, and the filter never changed an answer on the 1,000 random graphs.

**H4, cycle methods miss fan shapes: mostly supported.** A4 caught 49 of 54 cycles but only 25 of 88 fan-in and fan-out attempts; A5 caught 42 of 88 and no cycles.

**The best detector was not the one we proposed.** Counting fans alone is close to useless, because ordinary businesses also pay or collect from many accounts. Requiring a fan-out to be followed by a matching fan-in, or the reverse, raised precision from 0.3% to 78% on HI-Small and from 0.2% to 62% on LI-Small. It catches only those two shapes, so it complements A4.

**Scaling numbers need care.** The first 100,000 transfers span about 9 minutes and contain no cycles, so the small sizes mostly measure start-up cost. The fitted growth exponents (0.9 to 1.3) describe finished runs only and leave out the sizes where Johnson and unfiltered A4 failed.

**The tail matters little.** Leaving out everything after day 10 lowers HI-Small precision slightly (A4 8.2%, joins 72%) and does not change the order of the methods.

## 9. Limits

- The data is synthetic. Results show what the method can do, not a real-world rate.
- Settings were tuned and scored on the same HI-Small file, so its scores are optimistic. LI-Small is the fair test.
- Even A4's precision is low: on HI-Small about 9 of every 10 transfers it flags are not labelled as laundering.
- Amounts are not used. Some false alarms might be removed by checking that similar sums move round the loop.
- Timings are for pure Python on one machine. The growth rates matter more than the seconds.
- A flag is a reason for a person to look, not an accusation.

## References

1. Altman, E. et al. Realistic Synthetic Financial Transactions for Anti-Money Laundering Models. NeurIPS Datasets and Benchmarks, 2023. arXiv:2306.16424
2. Johnson, D. B. Finding All the Elementary Circuits of a Directed Graph. SIAM Journal on Computing 4(1), 1975.
3. Tarjan, R. E. Depth-First Search and Linear Graph Algorithms. SIAM Journal on Computing 1(2), 1972.
4. Kumar, R. and Calders, T. 2SCENT: An Efficient Algorithm for Enumerating All Simple Temporal Cycles. PVLDB 11(11), 2018.
