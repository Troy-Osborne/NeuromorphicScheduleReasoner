import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from workbench import checks


class CheckTests(unittest.TestCase):
    def test_isolated_child_and_legacy_fields(self):
        def fixture(argv, **kw):
            self.assertEqual(argv[1:4],["-B","-m","unittest"])
            self.assertNotEqual(kw["env"]["NSR_DATA_ROOT"],"live")
            self.assertEqual(Path(kw["env"]["NSR_WORKBENCH_DB"]).parent,Path(kw["env"]["NSR_DATA_ROOT"]))
            self.assertEqual(kw["timeout"],90)
            kw["stdout"].write(b"Ran 3 tests in 0.01s\n\nOK\n")
            return subprocess.CompletedProcess(argv,0)
        with patch.dict(os.environ,NSR_DATA_ROOT="live",NSR_WORKBENCH_DB="live.sqlite"):
            r=checks.run(invoke=fixture)
            self.assertEqual(os.environ["NSR_DATA_ROOT"],"live")
        self.assertTrue(r["ok"])
        self.assertEqual(r["tests"],3)
        self.assertIn("OK",r["log"])

    def test_failure_timeout_and_empty_discovery(self):
        def failed(argv,**kw):
            kw["stdout"].write(b"Ran 2 tests in 0.01s\nFAILED\n")
            return subprocess.CompletedProcess(argv,1)
        def timed(argv,**kw):
            raise subprocess.TimeoutExpired(argv,1)
        def empty(argv,**kw):
            return subprocess.CompletedProcess(argv,0)
        self.assertEqual(checks.run(invoke=failed)["status"],"failed")
        self.assertEqual(checks.run(invoke=timed)["status"],"timeout")
        self.assertEqual(checks.run(invoke=empty)["status"],"no_tests")
        with self.assertRaises(ValueError): checks.run("shell",invoke=empty)
