import copy
import unittest
from workbench import strategy_pool as P


class PoolTests(unittest.TestCase):
    def test_reproducible_paired_trials(self):
        p=P.example()
        a=P.experiment(p);b=P.experiment(p)
        self.assertEqual(a,b)
        for r in a["results"]:
            for t in r["trials"]:
                self.assertLessEqual(t["spent"],p["budget"])
                self.assertEqual(len({x["id"] for x in t["trace"]}),len(t["trace"]))
        self.assertEqual(a["scope"],"synthetic_development_only")
        self.assertEqual(a["physical_status"],"unknown")
        self.assertEqual(len(a["paired"]),len(a["results"])-1)

    def test_equal_policies_equal_metrics(self):
        p=P.example();p["search"]["method"]="none"
        p["candidates"][1]["weights"]=[2,0,0]
        a=P.experiment(p)
        self.assertTrue(all(v==0 for b in a["paired"][0]["benchmarks"].values() for v in b["delta"].values()))
        self.assertEqual(a["equivalent_policies"][0]["names"],["priority","uncertainty"])

    def test_preregistration_genetic_lineage(self):
        p=P.example();p["search"]["method"]="genetic"
        events=[];a=P.experiment(p,events.append)
        self.assertEqual(events[0]["event"],"freeze")
        self.assertTrue(any(x["method"]=="genetic" for x in a["lineage"]))
        for intent,outcome in zip(events[1::2],events[2::2]):
            self.assertEqual(intent["event"],"intent")
            self.assertEqual(outcome["result"]["candidate"],intent["candidate"])
        self.assertLessEqual(len(a["results"]),len(p["candidates"])+p["search"]["limit"])

    def test_invalid(self):
        for key,value in [("budget",True),("benchmarks",["discrimination","discrimination"]),
                          ("dev_seeds",[1,1]),("search",{"method":"pso","limit":2,"seed":1})]:
            p=P.example();p[key]=value
            with self.assertRaises(ValueError):P.validate(p)

    def test_cost_is_penalty(self):
        m=dict(gain=0,coverage=0,efficiency=0,budget_used=1)
        self.assertLess(P.score(m,dict(gain=0,coverage=0,efficiency=0,budget_used=1)),0)


if __name__=="__main__":
    unittest.main()
