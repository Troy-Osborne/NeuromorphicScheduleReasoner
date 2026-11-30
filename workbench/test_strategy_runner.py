import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench import strategy_runner as S


class RunnerTests(unittest.TestCase):
    def test_precommit_and_stop(self):
        action=dict(kind="run",action="unit_tests",predicted="pass")
        gate=dict(kind="gate",action="check_holdout_provenance",predicted="none")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"new"
            def act(name, directory):
                events=[json.loads(x) for x in (path/"ledger.jsonl").read_text().splitlines()]
                self.assertEqual(events[-1]["event"],"prediction")
                self.assertEqual(events[-1]["selected"],action)
                return "fail",[],{}
            with patch.object(S,"checkout",return_value="abc"),patch.object(S,"recommend",side_effect=[[action],[gate]]),patch.object(S,"run_action",side_effect=act) as runner:
                S.execute(path)
                self.assertEqual(runner.call_count,1)
            events=[json.loads(x) for x in (path/"ledger.jsonl").read_text().splitlines()]
            self.assertEqual([e["event"] for e in events],["start","prediction","outcome","prediction","stop"])
            self.assertFalse(events[2]["matches"])
            self.assertEqual(events[2]["prediction"],events[1]["id"])
            self.assertEqual(events[2]["context"]["unit_tests"],"fail")
            self.assertEqual(events[-1]["action"],"check_holdout_provenance")

    def test_unknown_action_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(S,"checkout",return_value="abc"),patch.object(S,"recommend",return_value=[dict(kind="run",action="holdout",predicted="pass")]),patch.object(S,"run_action") as runner:
                with self.assertRaises(ValueError):
                    S.execute(Path(tmp)/"new")
                runner.assert_not_called()

    def test_fresh_context_and_bounds(self):
        self.assertEqual(S.initial_context(),{"holdout":"unknown","physical_requested":False})
        with self.assertRaises(ValueError): S.execute(S.ROOT/"new")
        with self.assertRaises(ValueError): S.execute(Path("outside"),21)
        with self.assertRaises(ValueError): S.run_action("physical",Path("unused"))

    def test_sample_is_only_witness(self):
        rows=[dict(inputs=[int(x) for x in format(i,"012b")],arm=arm,
                   expected=int(i==0 and arm=="live"),observed=int(i==0 and arm=="live"),passed=True)
              for i in range(6) for arm in ("live","cut")]
        probe=dict(coverage="structured_sample",cut_sensitive_inputs=1,total=12,matched=12,verified=True,rows=rows)
        with tempfile.TemporaryDirectory() as tmp, patch.object(S,"invoke",return_value=dict(exit=0,stdout=json.dumps(probe),stderr="")):
            actual,_,details=S.run_action("cut_probe_diag",Path(tmp))
        self.assertEqual(actual,"witness")
        self.assertEqual(details["coverage"],"structured_sample")
        self.assertEqual(details["contrast_fraction"],1/6)


if __name__=="__main__":
    unittest.main()
