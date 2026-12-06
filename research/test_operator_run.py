import subprocess
import tempfile
import unittest
from pathlib import Path
from research import operator_run as op


class OperatorTests(unittest.TestCase):
    def test_failed_suite_is_retained_and_retry_can_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            def fake(code):
                def invoke(argv,stdout,**kwargs):
                    stdout.write(b"log\n")
                    return subprocess.CompletedProcess(argv,code)
                return invoke
            self.assertEqual(op.run_suite(folder,"x",["test"],invoke=fake(1))["exit_code"],1)
            self.assertEqual(op.run_suite(folder,"x",["test"],invoke=fake(0))["exit_code"],0)
            self.assertEqual(len(list(folder.glob("*.log"))),2)
            def forbidden(*args,**kwargs): self.fail("passed suite was rerun")
            saved=op.run_suite(folder,"x",["test"],invoke=forbidden)
            (folder/saved["log"]).write_text("changed")
            with self.assertRaisesRegex(ValueError,"changed test receipt"):
                op.run_suite(folder,"x",["test"],invoke=forbidden)
