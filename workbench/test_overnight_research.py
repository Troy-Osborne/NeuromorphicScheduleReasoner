import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from workbench import overnight_research as O


class Overnight(unittest.TestCase):
    def test_budget(self):
        self.assertFalse(O.admit(7259,7200))
        self.assertTrue(O.admit(7260,7200))

    def test_g0_blocks_native(self):
        decisions=[dict(kind="run",action="preflight",predicted="pass"),
                   dict(kind="gate",action="repair_g0")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(O.S,"checkout",return_value="abc"), \
             patch.object(O,"load_plans",return_value={}), patch.object(O,"recommend",side_effect=decisions), \
             patch.object(O,"preflight",return_value="fail"), patch.object(O,"native_job") as native:
            path=Path(tmp)/"new"
            result=O.run(path)
            self.assertEqual(result["reason"],"repair_g0")
            native.assert_not_called()
            events=[json.loads(l) for l in (path/"ledger.jsonl").read_text().splitlines()]
            self.assertEqual(events[2]["actual"],"fail")

    def test_native_failure_and_intent(self):
        job=dict(id="smoke",timeout_seconds=300)
        decisions=[dict(kind="run",action="preflight",predicted="pass"),
                   dict(kind="run",action="smoke",predicted="verified_grid"),
                   dict(kind="gate",action="repair_smoke")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(O.S,"checkout",return_value="abc"), \
             patch.object(O,"load_plans",return_value={"smoke":({},[job])}), \
             patch.object(O,"recommend",side_effect=decisions),patch.object(O,"preflight",return_value="pass"):
            path=Path(tmp)/"new"
            def attempt(*args):
                events=[json.loads(l) for l in (path/"ledger.jsonl").read_text().splitlines()]
                self.assertEqual(events[-1]["event"],"native_intent")
                return None
            with patch.object(O,"native_job",side_effect=attempt) as native:
                self.assertEqual(O.run(path)["reason"],"repair_smoke")
                self.assertEqual(native.call_count,1)

    def test_policy_cannot_bypass_driver_gates(self):
        context=dict(completed=[],failed=False,holdout="unknown")
        discovery=dict(kind="run",action="discovery",candidate="c00")
        smoke=dict(kind="run",action="smoke")
        for action in (discovery,smoke):
            with self.assertRaises(ValueError):
                O.authorize_action(context,action)
        context["g0"]="pass"
        O.authorize_action(context,smoke)
        with self.assertRaises(ValueError):
            O.authorize_action(context,discovery)
        context["smoke"]="pass"
        O.authorize_action(context,discovery)
        context["completed"].append("c00")
        with self.assertRaises(ValueError):
            O.authorize_action(context,discovery)
        context["failed"]=True
        with self.assertRaises(ValueError):
            O.authorize_action(context,dict(discovery,candidate="c01"))

    def test_exit_status(self):
        for reason,expected in (("repair_g0",1),("repair_smoke",1),
                                ("review_discovery",0),("budget_stop",0)):
            with patch.object(O,"run",return_value={"reason":reason}):
                self.assertEqual(O.main(["unused"]),expected)

    def test_pinned_plans(self):
        plans=O.load_plans()
        self.assertEqual(len(plans["smoke"][1]),4)
        self.assertEqual(len(plans["discovery"][1]),7)


if __name__=="__main__":
    unittest.main()
