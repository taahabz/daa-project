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

Space excludes the graph, O(n + m), and the output. Dω for A3w counts transfers anywhere in the window, not only later ones. The A4 bound omits a log d factor for the binary search at each extension. A5's joins cost extra, depending on how many transfers the flagged accounts' partners make.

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

## 4. Correctness

**The SCC filter loses no cycle.** Any two accounts on a cycle can reach each other along it, so they share a component. Every transfer on the cycle therefore joins accounts in the same component and is kept.

**A4 reports only temporal cycles.** A path is extended only by a later transfer, inside the window, to an unvisited account. It is reported only when it returns to its start.

**A4 misses none.** Take any temporal cycle of at most L hops, with transfers e₁, ..., eₖ in time order. The search starts once from e₁. Suppose it has followed e₁, ..., eᵢ. Then eᵢ₊₁ leaves the current account, is later than eᵢ, lies in the window, and leads to an unvisited account or back to the start. So it is followed too. By induction the whole cycle is found.

**A4 repeats none.** Times strictly increase, so the earliest transfer is unique, and only a search starting there can produce the cycle in order.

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

Four facts shape the experiments:

- **Recall has a ceiling.** 38% of laundering transfers belong to no listed pattern, so a shape detector has no particular reason to find them. We also report recall over listed transfers only.
- **Cycles are longer and slower than first assumed.** The 54 labelled cycles have 2 to 12 hops and last up to 96 hours. Within 72 hours, at most 25 of them could be caught.
- **Five of the 54 labelled cycles do not run forward in time**, so no temporal search can catch them. No labelled cycle has tied timestamps, so the strict rule costs nothing there.
- **The data has an artificial tail.** Days 1-10 hold almost everything. The last 8 days hold about 1,100 transfers, more than half of them laundering. Scores include this tail.

## 6. Method

**Settings.** L, w and k were chosen on HI-Small by best F1 from the grid in `experiments/config.json`, separately for A4, A5 and A5's joins, then frozen. The grid's upper limits were set after looking at HI-Small's labelled patterns. The LI-Small patterns file was summarised while the tools were being built, before its one scored run; no setting was taken from it.

**Metrics.** Precision, recall and F1 over transfers. An attempt counts as caught when at least half its transfers are flagged.

**Timing.** Median of three runs, with the graph already in memory, a 10-minute budget, and one process at a time on an ordinary Windows 11 laptop. Runs over budget, or over 5 million cycles, are marked DNF and never scored. After a DNF, larger sizes are not attempted. Memory is measured separately.

**Scaling slices** are the first m transfers by time. They measure cost only: short slices cut through laundering attempts.

**Nesting.** At the same L and w, everything A4 flags is flagged by A3w, and everything A3w flags is flagged by A3. A4 can therefore never have higher recall than A3 at equal L.

## 7. Results

_Pending: the experiments are running._

## 8. Discussion

_Pending._

## 9. Limits

- The data is synthetic. Results show what the method can do, not a real-world rate.
- Settings were tuned and scored on the same HI-Small file, so its scores are optimistic. LI-Small is the fair test.
- Amounts are not used. Some false alarms might be removed by checking that similar sums move round the loop.
- Timings are for pure Python on one machine. The growth rates matter more than the seconds.
- A flag is a reason for a person to look, not an accusation.

## References

1. Altman, E. et al. Realistic Synthetic Financial Transactions for Anti-Money Laundering Models. NeurIPS Datasets and Benchmarks, 2023. arXiv:2306.16424
2. Johnson, D. B. Finding All the Elementary Circuits of a Directed Graph. SIAM Journal on Computing 4(1), 1975.
3. Tarjan, R. E. Depth-First Search and Linear Graph Algorithms. SIAM Journal on Computing 1(2), 1972.
4. Kumar, R. and Calders, T. 2SCENT: An Efficient Algorithm for Enumerating All Simple Temporal Cycles. PVLDB 11(11), 2018.
