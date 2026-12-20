import itertools
import random
import unittest
from io import StringIO

import networkx as nx

from analyzer import components, fans, ordered_rows, transactions


class DetectionTests(unittest.TestCase):
    def test_scc_matches_networkx(self):
        rng = random.Random(3)
        for _ in range(50):
            graph = nx.DiGraph()
            graph.add_nodes_from(range(12))
            graph.add_edges_from((i,j) for i in graph for j in graph if rng.random()<0.12)
            self.assertEqual(set(map(frozenset,components(graph))),
                             set(map(frozenset,nx.strongly_connected_components(graph))))

    def test_temporal_matches_exhaustive_event_combinations(self):
        rng = random.Random(7)
        for n in range(2,7):
            for _ in range(60):
                rows = itertools.count()
                layers = [sorted((rng.randrange(8),next(rows)) for _ in range(rng.randint(1,3)))
                          for _ in range(n)]
                expected = set()
                for events in itertools.product(*layers):
                    for offset in range(n):
                        rotated = events[offset:] + events[:offset]
                        if all(a[0]<b[0] for a,b in itertools.pairwise(rotated)):
                            expected.update(i for _,i in events)
                self.assertEqual(ordered_rows(layers),expected)

    def test_fans_overlapping_windows(self):
        rng = random.Random(42)
        for _ in range(100):
            events = [(rng.randrange(30),rng.randrange(7),i) for i in range(45)]
            expected = set()
            for t,_,_ in events:
                active = [event for event in events if t-4<=event[0]<=t]
                if len({peer for _,peer,_ in active})>=4:
                    expected.update(row for _,_,row in active)
            self.assertEqual(fans({0:events},4,4),expected)

    def test_ibm_repeated_account_header_and_leading_zeros(self):
        text = ("Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,"
                "Amount Paid,Payment Currency,Payment Format,Is Laundering\n"
                "2022/09/01 00:00,001,A,002,A,8,USD,8,USD,Wire,1\n")
        record, = transactions(StringIO(text))
        self.assertEqual((record.sender,record.receiver),(("001","A"),("002","A")))
        self.assertTrue(record.label)


if __name__ == "__main__":
    unittest.main()
