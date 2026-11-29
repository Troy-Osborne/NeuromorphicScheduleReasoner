from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench import apparatus as A, sprint


class SprintTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"desk.sqlite"
        self.db = A.open_db(self.path)
        self.addCleanup(lambda: self.db.close())
        self.key = sprint.start(self.db)["id"]

    def finish(self):
        for _ in range(32):
            sprint.tick(self.db)
            result = sprint.report(self.db, self.key, True)
            if result["finished"]:
                return {s["id"]:s for s in result["stages"]}
        self.fail("Worker did not finish")

    def test_pause_restart_and_review(self):
        self.assertEqual(self.key,sprint.start(self.db)["id"])
        A.apply(self.db,"pause",{})
        sprint.tick(self.db)
        self.assertTrue(all(s["status"]=="waiting" for s in sprint.report(self.db,self.key)["stages"]))
        A.apply(self.db,"resume",{})
        sprint.tick(self.db)
        self.db.close()
        self.db=A.open_db(self.path)
        rows=self.finish()
        self.assertEqual(rows["octonion_replay"]["outcome"],"counterexample")
        self.assertEqual(rows["sedenion_boundary"]["outcome"],"counterexample")
        self.assertEqual(rows["component_controls"]["outcome"],"all_equal")
        self.assertEqual(rows["sedenion_control"]["outcome"],"all_equal")
        self.assertEqual(rows["alternate_probe"]["status"],"skipped")
        sprint.review(self.db,self.key,"Checked on Windows")
        self.assertEqual(sprint.report(self.db,self.key)["review"],"Checked on Windows")

    def test_failed_audit_blocks_descendants(self):
        with patch.object(sprint.oracle,"product",side_effect=lambda x,y:list(x)):
            rows=self.finish()
        self.assertEqual(rows["quaternion_control"]["status"],"error")
        self.assertTrue(all(s["status"]=="skipped" for n,s in rows.items() if n!="quaternion_control"))

    def test_new_revision_and_alternative_branch(self):
        plan=sprint.current()
        for stage in plan["stages"]:
            if stage["id"]=="sedenion_boundary":
                stage["script"]["operands"][0][0]=[1]+[0]*15
        with patch.object(sprint,"current",return_value=plan):
            other=sprint.start(self.db)["id"]
        self.assertNotEqual(other,self.key)
        self.finish()
        self.key=other
        rows=self.finish()
        self.assertEqual(rows["alternate_probe"]["status"],"done")
        self.assertEqual(rows["component_controls"]["status"],"skipped")
