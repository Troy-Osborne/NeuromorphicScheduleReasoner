import unittest
from unittest.mock import patch
from workbench import strategy_pool as P, strategy_tournament as T


class Tournament(unittest.TestCase):
    def study(self):
        s=T.example()
        s["pool"]["dev_seeds"]=[11,23]
        s["evaluation_seeds"]=[101,103]
        s["evaluations"]=3
        return s

    def test_equal_budget_and_reproducibility(self):
        s=self.study();a=T.experiment(s);self.assertEqual(a,T.experiment(s))
        self.assertEqual(len(a["arms"]),8)
        for arm in a["arms"]:
            self.assertEqual(arm["evaluations"],6)
            self.assertEqual(len({T.key(h["weights"]) for h in arm["history"][3:]}),3)
            self.assertEqual({t["seed"] for t in arm["evaluation"]["trials"]},{101,103})
        self.assertEqual(a["physical_status"],"unknown")

    def test_all_selection_precedes_evaluation(self):
        s=self.study();events=[];calls=[]
        evaluate=T.evaluate
        def observe(w,p,seeds):
            calls.append(tuple(seeds))
            return evaluate(w,p,seeds)
        with patch.object(T,"evaluate",side_effect=observe):
            a=T.experiment(s,events.append)
        split=next(i for i,e in enumerate(events) if e["event"]=="evaluation_freeze")
        self.assertTrue(all(e["event"] not in ("candidate_intent","candidate_outcome") for e in events[split+1:]))
        self.assertTrue(all(x==(11,23) for x in calls[:48]))
        self.assertTrue(all(x==(101,103) for x in calls[48:]))
        self.assertEqual(sum(len(s["pool"]["benchmarks"])*len(x) for x in calls),a["trial_budget"])

    def test_overlap_rejected(self):
        s=self.study();s["evaluation_seeds"]=[11,103]
        with self.assertRaises(ValueError):T.validate(s)

    def test_rule_zero_reproduces_original(self):
        p=P.example();w=[2,2,2]
        self.assertEqual(T.trial(w+[0,0],"discrimination",11,24)["metrics"],
                         P.trial(w,"discrimination",11,24)["metrics"])

    def test_matching_checks(self):
        s=self.study();p=s["pool"];a=T.evaluate([1,1,1,0,0],p,[101,103])
        b=T.evaluate([1,1,1,0,0],p,[101,104])
        with self.assertRaises(ValueError):T.contrast(p,a,b)

    def test_search_does_not_receive_evaluation_seed_list(self):
        s=self.study()
        original=T.search
        def check(p,*args):
            self.assertNotIn("evaluation_seeds",p)
            return original(p,*args)
        with patch.object(T,"search",side_effect=check):T.experiment(s)


if __name__=="__main__":
    unittest.main()
