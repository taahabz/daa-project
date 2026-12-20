# LaunderLens: working rules

University Algorithms (DAA) project. Python engine plus a static browser dashboard. Start with `docs/PLAN.md` for status; `docs/DESIGN.md` defines the algorithms.

## Rules

- **Where the `.docx` proposal and `docs/` disagree, `docs/` wins.** The reasons are in `docs/PROPOSAL_FIXES.md`.
- **A1-A6 are written from scratch.** No `networkx` in `launderlens/`. It is allowed in `tests/` as a second opinion.
- **Pure Python for the algorithms**, so timings compare algorithms and not languages. `numpy`/`pandas` are for loading, sorting and building arrays.
- **No recursion in A1-A4.** Python's stack limit fails on graphs this size. Use explicit stacks.
- **Never invent a result.** Tables stay blank until a run fills them. Every reported number comes from a file in `results/`.
- **A timed-out run is recorded as DNF**, never dropped, and its partial cycles are never scored as if complete.
- **Tests pass before any benchmark runs.**
- **Tune on HI-Small only.** LI-Small is run once with the frozen settings.
- **Benchmarks run alone**, one at a time, with nothing heavy open.
- `data/` is never committed.

## Conventions

- Accounts are integers `0..n-1`, mapped from `(bank, account)`. Time is integer minutes from the start of the file.
- An edge is identified by `eid`, its row number in the original CSV.
- `L` = maximum hops in a cycle, `w` = window in minutes, `k` = fan threshold.
- Every search returns its results, the number of edges explored, and whether it finished.

## Machine

Windows 11, 8 logical cores, about 16 GB RAM, Python 3.13. The installed `g++` is old MinGW 6.3, so do not plan on C++ extensions.

## Commands

```powershell
python -m pytest
```
