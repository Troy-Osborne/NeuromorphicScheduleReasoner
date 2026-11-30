import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from experiments import experiment_batch as B
from workbench import tournament_session as U, strategy_tournament as T, campaign_journal as J


class TournamentRecovery(unittest.TestCase):
    def study(self):
        s=T.example();s["methods"]=["random","genetic"];s["evaluations"]=1
        s["pool"]["dev_seeds"]=[11,23];s["evaluation_seeds"]=[101,103]
        return s

    def test_resume_reuses_and_full_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"study";s=self.study()
            original=T.evaluate;calls=[]
            def stop(w,p,seeds):
                calls.append(1)
                if len(calls)==3:raise KeyboardInterrupt
                return original(w,p,seeds)
            with patch.object(T,"evaluate",side_effect=stop):
                with self.assertRaises(KeyboardInterrupt):U.execute(root,s)
            result=U.execute(root)
            self.assertEqual(result["reused_evaluations"],2)
            self.assertGreater(result["new_evaluations"],0)
            self.assertEqual(B.read(root/"result.json"),T.experiment(s))
            self.assertTrue(U.execute(root,verify=True)["verified_by_recomputation"])
            self.assertEqual(U.execute(root)["new_evaluations"],0)

    def test_changed_published_result_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"study";U.execute(root,self.study())
            p=root/"result.json";result=B.read(p);result["physical_status"]="verified"
            J.atomic(p,result,replace=True)
            with self.assertRaises(ValueError):U.execute(root)

    def test_changed_study_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"study";U.execute(root,self.study())
            p=root/"study.json";s=B.read(p);s["evaluations"]=2;J.atomic(p,s,replace=True)
            with self.assertRaises(ValueError):U.execute(root)


if __name__=="__main__":unittest.main()
