import os
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import patch

from workbench import paths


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
                paths.save("version", "")
                self.assertEqual(paths.selected(), base)
            finally:
                for item in (paths.key_for("version"), key+"\\Versions", key):
                    try:
                        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, item)
                    except FileNotFoundError:
                        pass
