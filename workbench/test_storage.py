import os
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import patch

from workbench import paths


class WorkspaceFiles(unittest.TestCase):
    def test_external_batch_is_indexed_and_previewable(self):
        from workbench import apparatus, catalog
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            checkout, workspace=base/"code",base/"my data"
            checkout.mkdir()
            batch=workspace/"batches"/"job"
            batch.mkdir(parents=True)
            (batch/"result.json").write_text('{"observed":1}',encoding="utf-8")
            with patch.object(paths,"ROOT",checkout), patch.object(paths,"ACTIVE",workspace):
                with closing(apparatus.open_db(workspace/".nsr"/"workbench.sqlite")) as db:
                    catalog.scan(db,checkout)
                    item=catalog.snapshot(db)["artifacts"][0]
                    self.assertEqual(item["path"],"batches/job/result.json")
                    self.assertEqual(catalog.inspect_version(db,checkout,item["id"])["content"],{"observed":1})


@unittest.skipUnless(os.name == "nt", "Windows registry")
class StoragePreferences(unittest.TestCase):
    def test_inheritance_and_clear(self):
        import winreg
        key = "Software\\NSR-Workbench-Test-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as tmp, patch.object(paths, "KEY", key), patch.dict(os.environ):
            os.environ.pop("NSR_DATA_ROOT", None)
            base = Path(tmp).resolve()
            custom = base / "version location"
            try:
                paths.save("all", str(base))
                self.assertEqual(paths.selected(), base)
                paths.save("version", str(custom))
                self.assertEqual(paths.selected(), custom)
                os.environ["NSR_DATA_ROOT"] = str(base)
                self.assertEqual(paths.selected(), base)
                del os.environ["NSR_DATA_ROOT"]
                paths.save("all", [str(base),str(custom)], "sprint")
                self.assertEqual(paths.export_choices("sprint"), [str(base),str(custom)])
                paths.save("version", [str(custom)], "sprint")
                self.assertEqual(paths.export_choices("sprint"), [str(custom)])
                paths.save("version", [], "sprint")
                self.assertEqual(paths.export_choices("sprint"), [str(base),str(custom)])
                paths.save("version", "")
                self.assertEqual(paths.selected(), base)
            finally:
                for item in (paths.key_for("version"), key+"\\Versions", key):
                    try:
                        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, item)
                    except FileNotFoundError:
                        pass
