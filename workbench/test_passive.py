import sqlite3
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench import apparatus as A
from workbench import campaign
from workbench import launch
from workbench import operations


class PassiveDesk(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.sqlite"
        change=patch.object(A,"DB",self.path)
        change.start()
        self.addCleanup(change.stop)
        self.db=A.open_db()
        self.addCleanup(lambda:self.db.close())

    def plan(self, question, rounds):
        return campaign.submit(self.db,dict(schema="nsr.workbench.mix/1",question=question,
                               selectors=["quaternion.multiply"],rounds=rounds,shuffle_seed=1))["plan_sha256"]

    def test_interleaving_restart_and_review(self):
        a=self.plan("First?",3)
        launch.tick(self.db)
        b=self.plan("Urgent?",1)
        self.db.close()
        self.db=A.open_db()
        launch.tick(self.db)
        with self.assertRaises(ValueError):
            operations.review(self.db,a)
        operations.review(self.db,b)
        A.apply(self.db,"push",dict(selector="quaternion.multiply",count=1))
        for _ in range(3):
            launch.tick(self.db)
        x,y=operations.brief(self.db,a),operations.brief(self.db,b)
        self.assertEqual([c["result_id"] for c in x["cases"]],[1,4,5])
        self.assertEqual(y["cases"][0]["result_id"],2)
        self.assertEqual(len(A.state(self.db)["desk"]["runs"]),2)
        self.assertTrue(all(c["evidence"] for c in x["cases"]))

    def test_pause_fault_retry_and_idle_policy(self):
        self.assertIsNone(launch.tick(self.db))
        self.plan("Work?",1)
        A.apply(self.db,"pause",{})
        self.assertIsNone(launch.tick(self.db))
        A.apply(self.db,"resume",{})
        with patch.object(A.Q.worlds,"selected_experiment",side_effect=ValueError("sentinel")):
            self.assertIsNone(launch.tick(self.db))
        self.assertIn("sentinel",operations.dashboard(self.db)["fault"])
        self.assertIsNone(launch.tick(self.db))
        A.apply(self.db,"retry",{})
        self.assertIsNotNone(launch.tick(self.db))
        self.assertIsNone(launch.tick(self.db))
        A.apply(self.db,"enable_refill",{})
        self.assertIsNotNone(launch.tick(self.db))

    def test_old_records_stay_unattributed(self):
        old=self.path.with_name("old.sqlite")
        A.Q.initialize(old,["real"],False,17)
        # sqlite3.Connection.__exit__ commits or rolls back, but does not close.
        with closing(sqlite3.connect(old)) as legacy, legacy:
            legacy.execute("INSERT INTO results(task,case_id,evidence) VALUES('real',0,'{}')")
        migrated=A.Q.connect(old)
        try:
            self.assertEqual(migrated.execute("PRAGMA user_version").fetchone()[0],2)
            self.assertEqual(migrated.execute("SELECT COUNT(*) FROM results").fetchone()[0],1)
            self.assertEqual(operations.dashboard(migrated)["runs"],[])
        finally:
            migrated.close()
