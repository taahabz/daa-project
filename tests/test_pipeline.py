"""Loader, pattern matching and scoring, on a small mock file."""
import numpy as np
import pytest

from experiments.make_mock import KINDS, write
from launderlens.load import load
from launderlens.score import attempts_caught, transaction_scores
from launderlens.temporal import temporal_cycles


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("mock")
    write(folder, n=500, m=3000, per_kind=2)
    return folder, load(folder, "MOCK")


def test_loader_matches_raw_file(data):
    folder, d = data
    lines = (folder / "MOCK_Trans.csv").read_text().splitlines()[1:]
    assert d.m == len(lines)
    for eid in range(0, d.m, 97):
        c = lines[eid].split(",")
        assert d.accounts[d.src[eid]] == f"{int(c[1])}:{c[2]}"
        assert d.accounts[d.dst[eid]] == f"{int(c[3])}:{c[4]}"
        assert d.amount[eid] == float(c[7]) and d.label[eid] == (c[10] == "1")


def test_patterns_all_matched(data):
    _, d = data
    assert d.unmatched == 0
    assert sorted({k for k, _ in d.attempts}) == sorted(KINDS) and len(d.attempts) == 16
    assert all(d.label[eids].all() for _, eids in d.attempts)


def test_cache_gives_the_same_dataset(data):
    folder, d = data
    again = load(folder, "MOCK")
    for f in ("src", "dst", "time", "label", "amount", "currency", "accounts"):
        assert np.array_equal(getattr(d, f), getattr(again, f))
    assert again.attempts == d.attempts and again.start == d.start


def test_same_account_number_at_two_banks_is_two_accounts(tmp_path):
    row = "2022/09/01 00:0{},{},A,{},A,1.00,Euro,1.00,Euro,ACH,0"
    (tmp_path / "X_Trans.csv").write_text("h\n" + row.format(0, 1, 2) + "\n" + row.format(5, 2, 1))
    (tmp_path / "X_Patterns.txt").write_text("")
    d = load(tmp_path, "X")
    assert d.n == 2 and d.time.tolist() == [0, 5]
    assert load(tmp_path, "X").attempts == []


def test_planted_cycles_are_found(data):
    _, d = data
    found = {frozenset(c) for c in temporal_cycles(d.graph(), 8, 10 ** 6).cycles}
    planted = [frozenset(e) for k, e in d.attempts if k == "CYCLE"]
    assert planted and all(p in found for p in planted)


def test_slice_is_the_earliest_transfers(data):
    _, d = data
    g, span = d.first(100)
    assert g.m == 100 and span == np.sort(d.time)[99] - d.time.min()
    for s, t, e in zip(g.src, g.time, g.eid):
        assert t == d.time[e]


def test_scores():
    label = np.array([True, True, False, False, True])
    attempts = [("CYCLE", [0, 1]), ("FAN-IN", [4])]
    s = transaction_scores({0, 2}, label, attempts)
    assert (s["precision"], s["recall"], s["pattern_recall"]) == (0.5, 1 / 3, 1 / 3)
    assert s["f1"] == pytest.approx(0.4)
    assert attempts_caught({0, 2}, attempts) == {"CYCLE": [1, 1], "FAN-IN": [0, 1]}
    assert transaction_scores(set(), label, attempts)["precision"] is None


@pytest.mark.parametrize("seed", range(60))
def test_replay_matches_the_real_search(seed):
    import random

    from experiments.trace import EDGES, trace
    from launderlens.bounded import bounded_cycles
    from launderlens.graph import TemporalGraph
    r = random.Random(seed)
    # distinct account pairs, so A3's vertex cycles map one-to-one onto edges
    pairs = r.sample([(u, v) for u in range(6) for v in range(6) if u != v], 10)
    edges = EDGES if seed == 0 else [(u, v, r.randrange(40)) for u, v in pairs]
    g = TemporalGraph(6, *zip(*edges))
    steps, cycles = trace("A4", edges=edges)
    assert sorted(map(tuple, cycles)) == sorted(temporal_cycles(g, 4, 24).cycles)
    if seed == 0:  # the demo must show a loop only A3 accepts
        assert len(cycles) == 1 and len(trace("A3")[1]) == 2
    steps, cycles = trace("A3", edges=edges)
    assert sorted(tuple(edges[e][0] for e in c) for c in cycles) == sorted(bounded_cycles(g, 4).cycles)
