import tempfile
from pathlib import Path
import unittest
from research import generational_research as G,generation_verify as V
from experiments import experiment_batch as B
from workbench import strategy_pool as S

class Tests(unittest.TestCase):
    def test_replay(self):
        w=[4,0,0]
        self.assertEqual(V.panel(w,[101],True),V.panel(w,[101],False))
        r=S.trial(w,"discrimination",101,V.BUDGET)
        r["gained"]+=1
        with self.assertRaises(ValueError):V.check_trial(w,"discrimination",101,r)
    def test_candidate_and_seed_boundaries(self):
        cfg=G.config(64,0)
        seeds=[s for g in range(64) for p in G.panel_seeds(cfg,g) for s in p]+G.final_seeds(cfg)
        self.assertEqual(len(seeds),len(set(seeds)))
        for m in G.METHODS:
            ws=G.candidates([4,0,0],m,0,0)
            self.assertEqual(len({tuple(x) for x in ws}),G.LIMIT)
            self.assertNotIn((1,0,0),map(tuple,ws))
    def test_persistent_history_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"round"
            result=G.run(p,4,0,.1)
            self.assertEqual(result["completed"],4)
            self.assertEqual(G.run(p,4,0,.1),result)
            self.assertEqual(sum(v["attempted"] for v in result["method_knowledge"].values()),4)
            self.assertTrue((p/"final-evaluation.json").exists())
            cfg=B.read(p/"manifest.json")
            r=B.read(p/"generation-001.json");r["adaptive"]["retained"]=[4,4,4]
            G.atomic(p/"generation-001.json",r)
            with self.assertRaises(ValueError):G.restore(p,cfg)
    def test_stop_and_config(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"round";p.mkdir()
            G.atomic(p/"manifest.json",G.config(4,0));(p/"STOP").touch()
            self.assertEqual(G.run(p,4,0,.1)["state"],"operator_stop")
            (p/"STOP").unlink()
            self.assertEqual(G.run(p,4,0,.1)["completed"],4)
            with self.assertRaises(ValueError):G.run(p,5,0,.1)
if __name__=="__main__":unittest.main()
