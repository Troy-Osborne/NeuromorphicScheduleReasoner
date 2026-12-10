import concurrent.futures
from pathlib import Path
import tempfile
import unittest

from research import circuit_lab as lab


class LabTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)

    def test_composition_and_supervision(self):
        carry = lab.evaluate("carry")["table"]
        low = lab.evaluate("sum")["table"]
        for i, (a, b, n, e) in enumerate(lab.DOMAIN):
            self.assertEqual(2*carry[i]+low[i], a+b+n)
        for task, correct in (("fit-carry", 4), ("fit-sum", 0), ("fit-mixed", 0)):
            result = lab.evaluate(task)
            self.assertEqual(result["train_correct"], 12)
            self.assertEqual(result["test_correct"], correct)
            changed = result["table"].copy()
            for i in (0, 1, 14, 15):
                changed[i] ^= 1
            replay = lab.fit(task, changed)
            self.assertEqual(result["weights"], replay["weights"])
            self.assertEqual(replay["test_correct"], 4-correct)

    def test_independent_and_replayed(self):
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: lab.run(self.state, "fit-sum"), range(8)))
        self.assertTrue(all(row == results[0] for row in results))
        self.assertEqual(lab.board(self.state)["completed"], 1)
        self.assertEqual(lab.board(self.state)["next_task"], "inhibit")
        for task in lab.TASKS:
            lab.run(self.state, task)
        self.assertIsNone(lab.board(self.state)["next_task"])
        self.assertEqual(len(list((self.state / "circuit-lab-v1").iterdir())), 7)

    def test_preserve_mismatch(self):
        with self.assertRaises(ValueError):
            lab.run(self.state, "../bad")
        lab.run(self.state, "select")
        path = lab.location(self.state, "select")
        path.write_bytes(b"old")
        with self.assertRaises(ValueError):
            lab.run(self.state, "select")
        self.assertEqual(path.read_bytes(), b"old")
        self.assertEqual(lab.board(self.state)["tasks"][1]["status"], "conflict")
