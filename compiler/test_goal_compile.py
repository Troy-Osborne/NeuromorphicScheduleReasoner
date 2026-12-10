import copy
from pathlib import Path
import tempfile
import unittest
from compiler import goal_compile as G, model as M, verifier as V
from modal.composite_contract import read


class GoalCompileTests(unittest.TestCase):
    def test_parallel_recursive_schedule(self):
        spec=read(G.ROOT/"compiler/example_temporal_request.json")
        spec["capacity"]=4
        _,manifest=G.prolog_compile(spec)
        result=V.verify(manifest)
        self.assertEqual(len(result["rows"]),16)
        self.assertLess(result["result_at"],18)
        self.assertLessEqual(result["peak_compute_slots"],4)
        spec["deadline"]=1
        report,manifest=G.prolog_compile(spec)
        self.assertIsNone(manifest)
        self.assertEqual(report["status"],"no_schedule_within_model")

    def test_goal_and_reuse(self):
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)/"goal"
            s=G.compile_goal(folder,"or4",4,32)
            self.assertEqual(s["status"],"compiled")
            self.assertEqual(s["nodes"],3)
            self.assertEqual(s["correct_rows"],16)
            self.assertLessEqual(s["prolog_ticks"],s["serial_ticks"])
            a=read(folder/(s["asset_id"]+".json"))
            self.assertEqual(len(G.verify_asset(a)["rows"]),16)
            bad=copy.deepcopy(a);bad["physical_status"]="verified"
            bad["id"]=M.digest({k:v for k,v in bad.items() if k!="id"})
            with self.assertRaises(ValueError):G.verify_asset(bad)

    def test_low_resource(self):
        spec=read(G.ROOT/"compiler/example_temporal_request.json")
        _,m=G.prolog_compile(spec)
        self.assertEqual(V.verify(m)["result_at"],18)

if __name__=="__main__":unittest.main()
