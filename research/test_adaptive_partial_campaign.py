import tempfile
import unittest
from pathlib import Path
from modal import partial_composite as P
from research import adaptive_partial_campaign as A
from research.partial_probe_benchmark import fixture

class AdaptiveTests(unittest.TestCase):
    def test_exact_limit(self):
        _,model,_=fixture(2)
        exact,_=P.bounds(model)
        conservative,method=P.bounds(model,exact_limit=0)
        self.assertEqual(method,"conservative_set_propagation")
        for a,b in zip(exact,conservative):
            self.assertLessEqual(a,b)
        with self.assertRaises(ValueError):
            P.bounds(model,exact_limit=11)
    def test_budget_and_preconditions(self):
        for policy in A.POLICIES:
            result=A.episode(121,16,policy,budget=2)
            self.assertLessEqual(len(result["events"]),2)
            model=result["initial_model"]
            for event in result["events"]:
                self.assertEqual(event["prior_model_sha256"],A.digest(model))
                self.assertEqual({a["bit"] for a in event["alternatives"]},{0,1})
                model=P.observe(model,event["key"],event["row"],event["observed"])
                self.assertEqual(event["next_model_sha256"],A.digest(model))
            self.assertEqual(model,result["final_model"])
            if result["terminal"]=="unknown":
                self.assertEqual(len(result["events"]),2)
    def test_matched_fixtures_and_zero_budget(self):
        results=[A.episode(120,6,p,budget=0) for p in A.POLICIES]
        self.assertTrue(all(x["initial_model"]==results[0]["initial_model"] for x in results))
        self.assertTrue(all(not x["events"] for x in results))
    def test_incompatible_goal(self):
        x=A.episode(121,6,"targeted",budget=24)
        self.assertFalse(x["goal_matches_oracle"])
        self.assertEqual(x["terminal"],"contradicted")
    def test_smoke_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"new"
            summary=A.campaign(folder,smoke=True)
            self.assertEqual(summary["complete"],3)
            self.assertEqual(len(list(folder.glob("case-*.json"))),3)
            self.assertEqual(summary["physical_status"],"unknown")
            with self.assertRaises(FileExistsError):
                A.campaign(folder,smoke=True)
if __name__=="__main__":
    unittest.main()
