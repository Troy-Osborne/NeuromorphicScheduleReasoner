import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from modal import encoded_worlds as W
from modal import experiment_stream as Q


class WorldsTests(unittest.TestCase):
    def test_basis_and_reciprocals(self):
        i, j = (0, 1, 0, 0), (0, 0, 1, 0)
        self.assertEqual(W.multiply(i, j), (0, 0, 0, 1))
        self.assertEqual(W.multiply(j, i), (0, 0, 0, -1))
        self.assertEqual(W.component("square", i, j), (-1, 0, 0, 0))
        for width in W.WIDTH.values():
            x = tuple(range(1, width + 1))
            inv = W.component("inverse", x, x)
            self.assertEqual(W.multiply(x, inv), (1,) + (0,)*(width-1))
            self.assertEqual(W.multiply(inv, x), W.multiply(x, inv))
        self.assertIsNone(W.component("inverse", (0,), (0,)))

    def test_targeted_operation_and_kripke_export(self):
        result = W.selected_experiment("quaternion.multiply", 0)
        self.assertEqual(result, W.experiment("quaternion", 3))
        model = W.prolog_model(result)
        self.assertIn("fact(variant,equals_reference,false)", model)
        self.assertIn("closed(root,compare)", model)

    def test_conversions_and_worlds(self):
        self.assertEqual(W.bits_utf8(W.utf8_bits("τ🌿")), "τ🌿")
        v = W.from_vector("complex", ["2/3", -1])
        self.assertEqual(v, (Fraction(2, 3), -1))
        self.assertEqual(W.from_vector("complex", W.to_vector(v)), v)
        with self.assertRaises(ValueError):
            W.bits_utf8([True])
        self.assertFalse(W.experiment("quaternion", 3)["box"])
        self.assertTrue(W.experiment("quaternion", 3)["diamond"])
        self.assertIsNone(W.experiment("real", 12)["box"])
        self.assertEqual(W.rewrite([(0,1)], (0,1), (1,0)), [(1,0)])
        self.assertEqual(W.verdict([], True), {"box": True, "diamond": False})
        self.assertEqual(W.verdict([], False), {"box": None, "diamond": None})


class QueueTests(unittest.TestCase):
    def test_preemption_recovery_refill_and_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.db"
            Q.initialize(path, ["real", "graph"], False, 0)
            db, writer = Q.connect(path), Q.connect(path)
            try:
                self.assertEqual(Q.step(db)["task"], "real")
                Q.push(writer, ["bits", "text"])
                Q.push(writer, ["complex"])
                with patch.object(W, "experiment", side_effect=RuntimeError):
                    with self.assertRaises(RuntimeError):
                        Q.step(db)
                db.close()
                db = Q.connect(path)
                results = [Q.step(db) for _ in range(5)]
                self.assertEqual([r["task"] for r in results], ["complex", "bits", "text", "graph", "real"])
                self.assertEqual(results[-1]["case"], 1)
            finally:
                writer.close()
                db.close()

    def test_counterexamples_skip_unknown_and_keep_newest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.db"
            Q.initialize(path, ["real.inverse"], False, 0)
            db = Q.connect(path)
            try:
                first = Q.step(db)
                unknown = Q.step(db)
                self.assertIsNone(unknown["box"])
                Q.push(db, ["quaternion.multiply", "real.add"])
                second = Q.step(db)
                Q.step(db)
                self.assertEqual(Q.counterexamples(db, 1), [second])
                self.assertEqual(Q.counterexamples(db, 5), [second, first])
            finally:
                db.close()

    def test_shuffled_cycles(self):
        with tempfile.TemporaryDirectory() as tmp:
            sequences = []
            for i in range(2):
                path = Path(tmp) / str(i)
                Q.initialize(path, list(W.TASKS), True, 41)
                db = Q.connect(path)
                try:
                    sequences.append([Q.step(db)["task"] for _ in range(2 * len(W.TASKS))])
                finally:
                    db.close()
            self.assertEqual(*sequences)
            self.assertCountEqual(sequences[0][:len(W.TASKS)], W.TASKS)
            self.assertCountEqual(sequences[0][len(W.TASKS):], W.TASKS)


if __name__ == "__main__":
    unittest.main()
