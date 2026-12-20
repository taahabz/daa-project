# LaunderLens and RingTrace compared

RingTrace is the version built by our teammate ([taahabz/daa-project](https://github.com/taahabz/daa-project), commit `e6d2dbb`). Both projects ask the same question on the same IBM data. We ran RingTrace's tests (all 7 pass) and reproduced its full-file cycle results exactly.

## Decision

LaunderLens is the base of the final project. RingTrace's time check was added to it as algorithm A7.

## Side by side

| | LaunderLens | RingTrace |
|---|---|---|
| Tarjan's SCC | From scratch | From scratch |
| Johnson's algorithm | From scratch | NetworkX library |
| Temporal search | Searches transfer by transfer, with a time window | **Finds loops, then checks time; much faster, no window** |
| Graph searched | All 5 million transfers as one graph | 508 separate blocks of 10,000 rows |
| Fan detection | Fan-in, fan-out, and joins of the two | Fan-in and fan-out, by currency and amount |
| Scored on | HI-Small, then LI-Small with settings frozen | HI-Small |
| Per-pattern results | Yes | No |
| Tests | 1,515 cases, against brute force and NetworkX | 7 tests, also against exhaustive search |
| Dashboard | Ring viewer, search replay, benchmark charts | Ring viewer, benchmarks, **live analysis of an uploaded CSV** |

## Why RingTrace's 83% precision should not be reported

RingTrace reports about 83% precision for cycles, against 9% here. Most of that gap comes from the order of rows in the CSV, not from the algorithm.

The file is not sorted by time, and IBM's generator wrote the transfers of each laundering attempt next to each other. Cutting the file into blocks of 10,000 rows therefore puts each attempt, complete, into one block with little else that could form a loop.

| Row order | Attempts wholly inside one block | Temporal cycles: correct flags | False flags | Precision |
|---|---|---|---|---|
| As in the file | 327 of 327 | 369 | 74 | 83.3% |
| Sorted by time | 3 of 327 | 24 | 14 | 63.2% |

(Attempts with at least two transfers. Same code and settings in both rows.)

A bank would receive transfers in time order, so the second row is the realistic one, and it finds less than 0.5% of laundering. LaunderLens sorts by time and searches one graph, so row order cannot help it.

## What each gave the final project

- **From RingTrace:** finding account loops first, then using earliest arrival and latest departure to see which transfers fit in time order. We added the time window. At 5 million transfers this took 1.5 s against 15.4 s for our own search, with identical flags on HI-Small and LI-Small.
- **From LaunderLens:** everything else.
- **Not carried over:** RingTrace's live upload page. It would be a good addition.
