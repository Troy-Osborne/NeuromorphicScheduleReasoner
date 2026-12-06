import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from workbench import apparatus, auto_work, native


class AutoWorkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        location = patch.object(auto_work.paths, "ACTIVE", self.root)
        location.start()
        self.addCleanup(location.stop)
        self.db = apparatus.open_db(self.root / "test.sqlite")
        self.addCleanup(self.db.close)

    def test_deduplication_pause_and_native_exclusion(self):
        native_plan = "example"
        self.db.execute("INSERT INTO wb_plans VALUES (?, 'plan', '{}', 0)", (native_plan,))
        native_id = native.enqueue(self.db, native_plan)["run_id"]
        native.claim(self.db)
        ident = auto_work.start(self.db, "both", "smoke")["id"]
        self.assertEqual(ident, auto_work.start(self.db, "both", "smoke")["id"])
        self.assertIsNone(auto_work.claim(self.db))
        native.finish(self.db, native_id, 0)
        native.enqueue(self.db, native_plan)
        self.db.execute("UPDATE operator SET paused=1")
        self.assertIsNone(auto_work.claim(self.db))
        self.assertIsNone(native.claim(self.db))
        self.db.execute("UPDATE operator SET paused=0")
        self.assertIsNone(native.claim(self.db))
        self.assertEqual(auto_work.claim(self.db), (ident, "both", "smoke", 1))
        self.assertIsNone(native.claim(self.db))
        self.assertEqual(auto_work.claim(self.db), (ident, "both", "smoke", 2))
        with self.assertRaises(ValueError):
            auto_work.download(self.db, ident)

    def test_failed_run_packages_receipts_and_retries_same_folder(self):
        ident = auto_work.start(self.db, "both", "smoke")["id"]

        def campaign(root, name, profile, attempt):
            (root / f"{name}-{attempt:04}.log").write_text(name, encoding="utf-8")
            return {"exit_code": 1, "error": "bad receipt"} if name == "context" else {
                "exit_code": 0, "planned": 1, "completed": 1, "decisions": {"row": {
                    "status": "revise_prediction"
                }}
            }

        with patch.object(auto_work, "execute_campaign", side_effect=campaign):
            auto_work.run(self.db, *auto_work.claim(self.db))
        run = auto_work.snapshot(self.db)["runs"][0]
        self.assertEqual(run["status"], "failed")
        self.assertEqual(set(run["evidence"]["campaigns"]), {"context", "ladder"})
        with zipfile.ZipFile(auto_work.download(self.db, ident)["file"]) as archive:
            inventory = json.loads(archive.read("sha256.json"))
            self.assertEqual(set(inventory), {"evidence.json", "plan.json", "context-0001.log", "ladder-0001.log"})
            for name, expected in inventory.items():
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), expected)

        auto_work.retry(self.db, ident)
        self.assertEqual(auto_work.claim(self.db), (ident, "both", "smoke", 2))
        with self.assertRaises(ValueError):
            auto_work.download(self.db, ident)

    def test_verified_counterexample_completes_run(self):
        ident = auto_work.start(self.db, "ladder", "smoke")["id"]
        result = {"exit_code": 0, "planned": 1, "completed": 1,
                  "decisions": {"row": {"status": "revise_prediction"}}}
        with patch.object(auto_work, "execute_campaign", return_value=result):
            auto_work.run(self.db, *auto_work.claim(self.db))
        self.assertEqual(auto_work.snapshot(self.db)["runs"][0]["status"], "completed")
        self.assertTrue(Path(auto_work.download(self.db, ident)["file"]).is_file())
        with self.assertRaises(ValueError):
            auto_work.download(self.db, "../" + ident)
