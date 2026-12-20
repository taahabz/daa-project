# RingTrace — Does time order improve laundering-ring detection?

**CS-251 · Design & Analysis of Algorithms**

## Problem and scope

A reviewer sees a transfer from A to B, another from B to C and a third from C back to A. These links form a cycle even if the last transfer happened before funds could have arrived. RingTrace asks how much that distinction matters for detection accuracy and computational cost. Pakistan's removal from increased monitoring in October 2022 gives the project a local motivation. The experiments use IBM's synthetic banking network. [FATF plenary statement](https://www.fatf-gafi.org/en/publications/high-risk-and-other-monitored-jurisdictions/documents/increased-monitoring-october-2022.html) · [IBM dataset and generation notes](https://github.com/IBM-Labs/AML-Data)

## Design and correctness

Each input record has a unique row number. Accounts use a bank identifier and an account identifier together. Parallel transfers between two accounts remain distinct. Labels are read for scoring and stay outside detector decisions.

1. Build a directed graph and index the dated transfers on each edge. Iterative Tarjan decomposition costs O(V + E). Every vertex on a cycle can reach every other vertex on that cycle, so discarding singleton components after removing self-links preserves every candidate ring.
2. Run NetworkX's unbounded Johnson enumeration inside the remaining components. Its output-sensitive account-cycle bound is O((V + E)(C + 1)), where C counts elementary cycles. Dense components may contain exponentially many cycles. The configurable cap aborts enumeration rather than reporting a truncated score.
3. For each cycle, consider every edge as a possible starting point. In one rotation, greedily taking the earliest usable event gives the earliest feasible prefix by induction. Reversing the argument gives the latest feasible suffix. An event between those strict bounds can join the two into a complete ordered traversal. Union over rotations and row identifiers yields every qualifying transfer. For k legs with at most m events per leg, the bound after sorting is O(k² log(m + 1) + T), where T counts enumerated qualifying entries including repetitions.
4. Group transfers by account, currency and direction. Sort each group and slide an inclusive time window while maintaining distinct counterparty counts. When the threshold is met, mark newly covered rows. The scan is linear after sorting, for O(N log N) total time. Defaults are five distinct counterparties in 60 minutes, up to 1,000 units per transaction in its currency. These thresholds are experimental.

## Evaluation

Each transaction contributes once per detector. Precision is TP / (TP + FP), recall is TP / (TP + FN), and an undefined denominator yields a missing value. The full file contains 5,078,345 transfers and 5,177 positive labels. The file-order blocks below contain at most 10,000 rows each. The time-ordered search requires strictly increasing minute timestamps.

| Detector | True positives | False positives | False negatives | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Static cycles | 404 | 84 | 4,773 | 82.79% | 7.80% |
| Time-ordered cycles | 369 | 74 | 4,808 | 83.30% | 7.13% |
| Fan-in | 26 | 9,129 | 5,151 | 0.28% | 0.50% |
| Fan-out | 282 | 186,903 | 4,895 | 0.15% | 5.45% |
| Time-ordered or either fan | 677 | 196,104 | 4,500 | 0.34% | 13.08% |

Requiring time order removed 10 false alerts and 35 true alerts. Because every ordered ring is also a static ring, temporal filtering alone cannot increase recall on identical inputs. The combined rule caught another 308 labelled transactions beyond the temporal detector, at a cost of 196,030 additional false alerts. An analyst would face a substantially larger review queue.

## Block-size experiment

On the identical first million rows, 100 blocks produced 11 time-ordered cycles and flagged 47 true and 12 false transactions. One graph produced 49 time-ordered cycles and flagged 60 true and 97 false transactions. Joining blocks recovered patterns across boundaries, increasing both label coverage and review volume. On the single graph, static precision was 40.12% and temporal precision was 38.22%. Improved precision is therefore an empirical question even though a drop in alert count is guaranteed.

## Scaling and limitations

Median end-to-end runtimes across three runs at a fixed block size were 0.036 s for 10,000 rows, 0.334 s for 100,000 and 4.103 s for 1 million on the development machine. A separate full-file run took 26.91 s. The Benchmarks tab shows individual timings. These measurements describe bounded-block throughput. For a single dense graph, the number of cycles can dominate runtime. File-order boundaries miss spanning patterns, minute timestamps hide within-minute ordering, and currency units have different values. The data supplies transaction labels, so the reported precision and recall apply to transactions rather than entire rings. Ordered transfers alone cannot establish the provenance of money or the intent of an account holder.

## Demonstration

Open the dashboard and select Teaching fixture. Two static cycles appear, but only one has a strictly increasing traversal. Step through its three CSV rows in Ring explorer. In Run analysis, increase the fan threshold from five to six and rerun the fixture. The fan flags disappear because each hub has only five counterparties. Switch to the two million-row-prefix experiments to show how block boundaries affect the same underlying data.

## Reproduction and validation

The README contains setup and execution commands. The test suite compares temporal flags against exhaustive event combinations, fan flags against exhaustive windows and SCCs against an independent NetworkX call. End-to-end tests cover CSV ingestion, the labelled fixture, input validation and label independence.
