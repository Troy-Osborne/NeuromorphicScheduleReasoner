import unittest
from workbench import operator_advice as A


class AdviceTests(unittest.TestCase):
    def advice(self, *, desk=None, pending=0, native=(), auto=(), catalog=None):
        d=dict(fault=None,paused=False,online=True,runs=[])
        d.update(desk or {})
        return A.advise(d,pending,native,auto,catalog or {})

    def test_precedence_and_no_readiness_claim(self):
        running=[dict(status="running")]
        failed=[dict(status="failed")]
        self.assertEqual(self.advice(desk={"fault":"bad"},native=running)["key"],"fault")
        r=self.advice(desk={"paused":True},native=running,auto=failed)
        self.assertEqual(r["key"],"running")
        self.assertFalse(r["auto_execute"])
        self.assertEqual(r["physical_readiness"],"unverified")
        self.assertEqual(self.advice(auto=failed)["tab"],"auto_work")

    def test_review_pause_offline_and_queue(self):
        self.assertEqual(self.advice(desk={"runs":[dict(done=2,budget=2,reviewed=False)]})["key"],"review")
        self.assertEqual(self.advice(desk={"paused":True},pending=1)["key"],"paused")
        self.assertEqual(self.advice(desk={"online":False})["key"],"offline")
        self.assertEqual(self.advice(auto=[dict(status="queued")])["tab"],"auto_work")
        self.assertEqual(self.advice(catalog={"errors":["unreadable"]})["key"],"index_errors")
        self.assertEqual(self.advice()["key"],"preflight")
