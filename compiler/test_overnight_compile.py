import copy
from pathlib import Path
import tempfile
import unittest
from compiler import overnight_compile as N, goal_compile as G, model as M
from modal.composite_contract import read

class OvernightTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(len(N.cases("vps")),288)
        self.assertEqual(len(N.cases("native")),24)
        self.assertEqual(len({M.digest(c) for c in N.cases("vps")}),288)
    def test_resume(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"run"
            a=N.run(p,"smoke",.1)
            self.assertEqual(a["completed"],3)
            self.assertEqual(a["outcomes"],{"found":2,"no_schedule_within_model":1})
            self.assertEqual(N.run(p,"smoke",.1)["completed"],3)
            cfg=read(p/"manifest.json");self.assertEqual(len(N.restore(p,cfg)),3)
            record=read(p/"case-0000.json")
            record["record"]["result"]["ticks"]+=1
            record["sha256"]=M.digest(record["record"])
            (p/"case-0000.json").write_text(__import__("json").dumps(record))
            with self.assertRaises(ValueError):N.restore(p,cfg)
    def test_stop(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"run"
            N.run(p,"smoke",.1,1)
            (p/"STOP").touch()
            self.assertEqual(N.run(p,"smoke",.1,1)["completed"],1)
            with self.assertRaises(ValueError):N.run(p,"smoke",.1,2)
if __name__=="__main__":unittest.main()
