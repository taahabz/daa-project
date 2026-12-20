"""Every algorithm against brute force on random multigraphs, plus hand cases."""
import random

import networkx as nx
import pytest

from launderlens import brute
from launderlens.bounded import bounded_cycles, transfers_on
from launderlens.fan import fan_in, fan_out, gather_scatter, scatter_gather
from launderlens.graph import TemporalGraph
from launderlens.johnson import johnson
from launderlens.loops_first import loops_first
from launderlens.scc import scc_filter, tarjan
from launderlens.temporal import temporal_cycles, windowed_cycles


def graph(n, edges):
    return TemporalGraph(n, *([e[i] for e in edges] for i in range(3)))


def random_case(seed):
    """Small graphs with parallel edges, self-loops and many tied times."""
    r = random.Random(seed)
    n = r.randint(2, 6)
    m = r.randint(0, 16)
    horizon = r.choice([3, 10, 40])
    edges = [(r.randrange(n), r.randrange(n), r.randint(0, horizon)) for _ in range(m)]
    return n, edges, r.randint(2, 6), r.randint(0, horizon)


def canon(cycles):
    """Rotate each cycle to start at its lowest id, checking for duplicates."""
    out = [c[c.index(min(c)):] + c[:c.index(min(c))] for c in cycles]
    assert len(out) == len(set(out)), "a cycle was reported twice"
    return set(out)


SEEDS = range(1000)


@pytest.mark.parametrize("seed", SEEDS)
def test_against_brute_force(seed):
    n, edges, L, w = random_case(seed)
    g = graph(n, edges)
    f = scc_filter(g)

    comp = tarjan(n, *g.simple())
    assert [[a == b for b in comp] for a in comp] == brute.same_component(n, edges)

    a2, a3 = canon(brute.vertex_cycles(n, edges)), canon(brute.vertex_cycles(n, edges, min(L, n)))
    a3w = canon(brute.windowed(n, edges, L, w))
    for h in (g, f):  # the filter must never change an answer
        assert canon(johnson(h).cycles) == a2
        assert canon(bounded_cycles(h, L).cycles) == a3
        assert canon(windowed_cycles(h, L, w).cycles) == a3w
        for strict in (True, False):
            want = canon(brute.temporal(n, edges, L, w, strict))
            assert canon(temporal_cycles(h, L, w, strict).cycles) == want

    on = lambda cycles: {e for c in cycles for e in c}
    strict_eids = on(temporal_cycles(g, L, w).cycles)
    for h in (g, f):
        assert loops_first(h, L, w).flagged == on(brute.temporal(n, edges, L, w))
    loose_eids = on(temporal_cycles(g, L, w, strict=False).cycles)
    assert strict_eids <= loose_eids <= on(a3w) <= transfers_on(g, a3)

    flipped = [(v, u, t) for u, v, t in edges]
    for k in (2, 3):
        assert on(a.eids for a in fan_out(g, w, k)) == brute.fan_out_eids(n, edges, w, k)
        assert on(a.eids for a in fan_in(g, w, k)) == brute.fan_out_eids(n, flipped, w, k)


@pytest.mark.parametrize("seed", range(40))
def test_larger_graphs_against_networkx(seed):
    r = random.Random(seed)
    n = 25
    edges = [(r.randrange(n), r.randrange(n), r.randint(0, 99)) for _ in range(50)]
    g = graph(n, edges)
    ref = nx.DiGraph([(u, v) for u, v, _ in edges if u != v])
    ref.add_nodes_from(range(n))
    assert canon(johnson(g).cycles) == canon([tuple(c) for c in nx.simple_cycles(ref)])
    assert canon(bounded_cycles(g, 5).cycles) == canon(
        [tuple(c) for c in nx.simple_cycles(ref, length_bound=5)])
    assert len(set(tarjan(n, *g.simple()))) == nx.number_strongly_connected_components(ref)


def ring(times):
    n = len(times)
    return graph(n, [(i, (i + 1) % n, t) for i, t in enumerate(times)])


def test_hop_limit_is_exact():
    g = ring([1, 2, 3, 4])
    for search in (lambda L: temporal_cycles(g, L, 10), lambda L: windowed_cycles(g, L, 10),
                   lambda L: bounded_cycles(g, L)):
        assert len(search(4).cycles) == 1
        assert search(3).cycles == []


def test_window_limit_is_inclusive():
    g = ring([0, 5, 10])
    assert len(temporal_cycles(g, 3, 10).cycles) == 1
    assert temporal_cycles(g, 3, 9).cycles == []


def test_wrong_order_is_caught_only_without_time():
    g = ring([3, 2, 1])
    assert temporal_cycles(g, 3, 10).cycles == []
    assert len(windowed_cycles(g, 3, 10).cycles) == 1
    assert len(bounded_cycles(g, 3).cycles) == 1


def test_all_times_tied():
    g = ring([7, 7, 7])
    assert temporal_cycles(g, 3, 10).cycles == []
    assert temporal_cycles(g, 3, 10, strict=False).cycles == [(0, 1, 2)]


def test_long_ring_does_not_hit_recursion_limit():
    n = 50_000
    g = ring(list(range(n)))
    assert len(set(tarjan(n, *g.simple()))) == 1
    assert len(johnson(g).cycles) == 1


def test_budget_gives_dnf():
    n = 14
    g = graph(n, [(u, v, 0) for u in range(n) for v in range(n) if u != v])
    for res in (johnson(g, budget=0.05), bounded_cycles(g, n, budget=0.05),
                temporal_cycles(g, n, 1, strict=False, budget=0.05),
                windowed_cycles(g, n, 1, budget=0.05), loops_first(g, n, 1, budget=0.05)):
        assert not res.finished


def test_scatter_gather_and_gather_scatter():
    # 0 pays 1, 2, 3, who all pay 4; 4 then pays 5, 6, 7.
    edges = ([(0, v, v) for v in (1, 2, 3)] + [(v, 4, 10 + v) for v in (1, 2, 3)]
             + [(4, v, 15 + v) for v in (5, 6, 7)])
    g = graph(8, edges)
    outs, ins = fan_out(g, 10, 3), fan_in(g, 10, 3)
    assert scatter_gather(g, outs, 10) == [(0, 4, frozenset({1, 2, 3}), frozenset(range(6)))]
    assert gather_scatter(ins, outs, 10) == [(4, frozenset(range(3, 9)))]
    assert gather_scatter(ins, outs, 6) == []  # fan-out starts 7 after the fan-in ends
    # Same shape, but the receivers pay BEFORE they are paid.
    early = graph(5, [(0, v, 20 + v) for v in (1, 2, 3)] + [(v, 4, v) for v in (1, 2, 3)])
    assert scatter_gather(early, fan_out(early, 10, 3), 10) == []


def test_johnson_stops_at_the_memory_limit(monkeypatch):
    monkeypatch.setattr("launderlens.graph.MAX_STORED_HOPS", 100)
    n = 8
    res = johnson(graph(n, [(u, v, 0) for u in range(n) for v in range(n) if u != v]))
    assert not res.finished and res.stopped_by == "memory limit"
    assert sum(map(len, res.cycles)) <= 100


@pytest.mark.parametrize("seed", range(400))
def test_derived_control_flags_match_the_search(seed):
    from experiments.control import windowed_flags
    n, edges, L, w = random_case(seed)
    g = graph(n, edges)
    want = {e for c in windowed_cycles(g, L, w).cycles for e in c}
    assert windowed_flags(g, bounded_cycles(g, L).cycles, w) == want
