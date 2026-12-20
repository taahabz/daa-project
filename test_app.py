import unittest

from app import execute, ROOT


class AppTests(unittest.TestCase):
    def setUp(self):
        self.settings = dict(dataset="demo",limit=1000,block_size=1000,minutes=60,peers=5,max_amount=1000)

    def test_end_to_end_demo(self):
        run=execute(self.settings)
        self.assertEqual((run["rows"],run["cycles"],run["ordered_cycles"]),(16,2,1))
        expected = {"Static cycles":(3,3),"Temporal cycles":(3,0),"Fan-in":(5,0),
                    "Fan-out":(5,0),"Temporal or fan":(13,0)}
        for name,(tp,fp) in expected.items():
            self.assertEqual((run["metrics"][name]["TP"],run["metrics"][name]["FP"]),(tp,fp))
        self.assertEqual([r[0] for r in run["ring_examples"][0]],[1,2,3])

    def test_upload_and_scoring_are_label_independent(self):
        rows=(ROOT/"demo.csv").read_text().splitlines()
        clean="\n".join([rows[0]]+[r[:-1]+"0" for r in rows[1:]])
        run=execute(dict(self.settings,dataset="upload",csv=clean))
        self.assertEqual(run["metrics"]["Temporal or fan"]["FP"],13)
        self.assertIsNone(run["metrics"]["Temporal or fan"]["recall"])

    def test_controlled_failures(self):
        for changes in [dict(dataset="upload",csv="a,b\n1,2"),dict(minutes=-1),dict(dataset="../test"),
                        dict(max_amount="NaN"),dict(block_size=True)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                execute(dict(self.settings,**changes))
