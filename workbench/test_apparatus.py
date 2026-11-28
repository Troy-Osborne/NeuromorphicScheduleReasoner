import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from workbench import apparatus as A


class ApparatusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch.object(A, "DB", Path(tmp.name)/"test.sqlite")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.db = A.open_db()
        self.addCleanup(self.db.close)

    def test_definition_measurement_and_second_order_class(self):
        A.apply(self.db,"structure",dict(name="negSquare", first="square", second="negate"))
        self.assertEqual(A.state(self.db)["unprobed"], ["negSquare"])
        A.apply(self.db,"probe",dict(name="negSquare"))
        A.apply(self.db,"class",dict(name="originEven", first="even", second="zero_preserving"))
        s = A.state(self.db)
        self.assertEqual(s["unprobed"], [])
        p = s["probes"][0]
        self.assertEqual(p["matches"], ["originEven"])
        self.assertEqual(p["rows"][0],[-4,-16])
        self.assertEqual(p["properties"]["nonnegative"]["counterexamples"],[-4,-3,-2,-1,1,2,3,4])
        again = A.open_db()
        try:
            self.assertEqual(A.state(again)["probes"], s["probes"])
        finally:
            again.close()

    def test_priority_and_limits(self):
        A.apply(self.db,"push",dict(selector="quaternion.multiply",count=100))
        A.apply(self.db,"step",{})
        s=A.state(self.db)
        self.assertEqual(s["pending"],99)
        self.assertIs(s["recent"][0]["box"],False)
        with self.assertRaises(ValueError):
            A.apply(self.db,"push",dict(selector="graph",count=10001))

    def test_bad_definition_rolls_back(self):
        with self.assertRaises(ValueError):
            A.apply(self.db,"class",dict(name="bad", first="even", second="even"))
        self.assertFalse(A.state(self.db)["classes"])

    def test_campaign_and_snapshot(self):
        import json
        import sqlite3
        import zipfile
        from workbench import campaign
        plan = dict(schema="nsr.workbench.mix/1",question="test",selectors=["real.multiply","quaternion.multiply"],
                    rounds=2,shuffle_seed=3)
        self.assertEqual(campaign.submit(self.db,plan)["queued"],4)
        with self.assertRaises(sqlite3.IntegrityError):
            campaign.submit(self.db,plan)
        for _ in range(4):
            A.apply(self.db,"step",{})
        path=A.DB.with_suffix(".zip")
        report=campaign.export(self.db,path)
        self.assertEqual(report["completed"],4)
        self.assertEqual(report["box_counts"]["quaternion.multiply"]["false"],1)
        with zipfile.ZipFile(path) as z:
            self.assertEqual(json.loads(z.read("summary.json")),report)
        with self.assertRaises(FileExistsError):
            campaign.export(self.db,path)

    def test_campaign_button_disappears_after_submission(self):
        self.assertTrue(A.state(self.db)["campaign_available"])
        result = A.apply(self.db,"campaign",{})
        self.assertEqual(result["queued"], 1000)
        self.assertFalse(A.state(self.db)["campaign_available"])
