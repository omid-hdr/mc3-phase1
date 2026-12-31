"""Regression checks for the browser/Python boundary."""
import json
import unittest
from dataclasses import asdict
from demo import read_tasks, ROOT
from lab import evaluate


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.payload = dict(cores=2, end=40,
                            tasks=[asdict(t) for t in read_tasks(ROOT/"recovery.txt")])

    def test_compare_processors(self):
        for cores, high in ((1,5),(2,3)):
            result = evaluate(dict(self.payload, cores=cores))
            self.assertEqual([(t,m) for t,_,_,k,m,_,_ in result["events"]
                              if k in ("switch","reset")], [(1,"MID"),(high,"HI"),(20,"LO")])

    def test_reproducible_input(self):
        g = dict(n=6, u=.95, seed=42, hc=30, mc=30, stress=True)
        ts = evaluate(dict(generate=g))
        self.assertEqual(ts, evaluate(dict(generate=g)))
        payload = json.loads(json.dumps(dict(self.payload, **ts)))
        self.assertTrue(evaluate(payload)["spans"])

    def test_invalid_budget(self):
        self.payload["tasks"][0]["budgets"] = [5,2,1]
        with self.assertRaises(ValueError):
            evaluate(self.payload)

    def test_no_duplicate_names(self):
        self.payload["tasks"][1]["name"] = "H"
        with self.assertRaises(ValueError):
            evaluate(self.payload)

    def test_reject_infeasible(self):
        a = dict(name="A",level="HC",period=10,budgets=[1,2,6],demand=[2])
        with self.assertRaisesRegex(ValueError, "نگاشت"):
            evaluate(dict(cores=1,end=20,tasks=[a,dict(a,name="B")]))
