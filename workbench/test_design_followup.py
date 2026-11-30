import json
import sqlite3
import unittest

from workbench import design_worlds as D
from workbench.property_lab import canonical, digest


class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.db.close)
        D.initialize(self.db)
        self.target = [int(i >= 12) for i in range(16)]
        self.obj = D.declare(self.db, "AND", self.target)["id"]

    def route(self, part="and", steps=None):
        return D.propose(self.db, self.obj, None, part, "Compare",
                         steps or [dict(part=part, inputs=["a", "b"])])["id"]

    def report(self, world):
        return next(w for w in D.inspect(self.db, self.obj)["worlds"] if w["id"] == world)

    def test_plan_is_deterministic_and_predicts_cuts(self):
        world = self.route()
        self.assertIsNone(self.report(world)["followup"])
        D.check(self.db, world)
        report = self.report(world)
        plan = report["followup"]
        self.assertEqual(report["evidence_status"], "verified")
        self.assertEqual(plan, self.report(world)["followup"])
        self.assertEqual(plan["id"], digest({k:v for k,v in plan.items() if k != "id"}))
        self.assertEqual(plan["expected_live_table"], self.target)
        self.assertEqual(plan["physical_status"], "unknown")
        self.assertEqual(plan["execution_status"], "design_only")
        self.assertEqual(plan["isolated_instances"][0]["expected_local_table"], [0,0,0,1])
        for cut in plan["binding_interventions"]:
            self.assertEqual(cut["expected_table"], [0]*16)
            self.assertEqual(cut["changed_rows"], [12,13,14,15])
            self.assertEqual(cut["unchanged_rows"], list(range(12)))
        self.assertEqual(report["request"]["nodes"][0]["args"], [{"input":"a"},{"input":"b"}])

    def test_counterexample_never_produces_physical_plan(self):
        world = self.route("xor")
        D.check(self.db, world)
        report = self.report(world)
        self.assertEqual(report["evidence_status"], "verified")
        self.assertTrue(report["evidence"]["result"]["mismatch_indices"])
        self.assertIsNone(report["followup"])

    def test_unused_binding_is_a_control(self):
        world = self.route(steps=[dict(part="not", inputs=["n"]),
                                  dict(part="and", inputs=["a","b"])])
        D.check(self.db, world)
        cut = self.report(world)["followup"]["binding_interventions"][0]
        self.assertFalse(cut["discriminating"])
        self.assertEqual(cut["unchanged_rows"], list(range(16)))

    def test_stale_or_corrupt_receipt_excluded_from_comparison(self):
        first, second = self.route(), self.route("xor")
        D.check(self.db, first)
        D.check(self.db, second)
        self.assertIsNotNone(D.inspect(self.db, self.obj)["discriminator"])
        old = self.report(first)["evidence"]
        body = {k:v for k,v in old.items() if k != "id"}
        body["source_sha256"] = "old"
        self.db.execute("UPDATE wb_design_checks SET body=? WHERE id=?",
                        (canonical(body), old["id"]))
        self.assertEqual(self.report(first)["evidence_status"], "stale_evaluator")
        self.assertIsNone(self.report(first)["followup"])
        self.assertIsNone(D.inspect(self.db, self.obj)["discriminator"])
        body["source_sha256"] = old["source_sha256"]
        body["result"]["observed_table"][0] = 1
        # Even a self-consistent forged hash is insufficient.
        self.db.execute("UPDATE wb_design_checks SET id=?,body=? WHERE id=?",
                        (digest(body), canonical(body), old["id"]))
        self.assertEqual(self.report(first)["evidence_status"], "invalid_receipt")
        self.assertIsNone(self.report(first)["followup"])
