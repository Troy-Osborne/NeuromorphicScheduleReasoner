import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import maze_receipts
from experiments.analyze_maze import validate_manifest
from experiments.summarize_tempo import validate_rows
from modal.boolean_composites import experiment


class EvidenceTests(unittest.TestCase):
    def test_composite_substitutions_are_exact_and_controls_are_detected(self):
        result = experiment()
        self.assertEqual(len(result["component_checks"]), 15)
        self.assertTrue(all(row["prediction_matches"] for row in result["component_checks"]))
        self.assertEqual([len(row["mismatch_indices"]) for row in result["substitutions"]], [0, 0, 16])
        self.assertEqual(result["physical_status"], "unknown")

    def test_maze_requires_exact_complete_manifest(self):
        plan = {"schema": maze_receipts.SCHEMA, "protocol": "maze_benchmark_v3", "split": "dev",
                "layouts": {"dev_100": {"sha256": "a" * 64, "size": 7}},
                "arms": {"random": {"kind": "random"}}, "seeds": [0, 1], "max_decisions": 3,
                "source_hashes": {"runner.py": "b" * 64}, "environment": {"device": "cpu"}}
        rows = [dict(maze_receipts.factors(plan, "random", "dev_100", seed),
                     record_type="maze_episode", status="complete", success=False,
                     decisions=3, no_action_count=0, collisions=1) for seed in plan["seeds"]]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            path.write_text(json.dumps(plan))
            self.assertEqual(validate_manifest(path, rows)["episodes"], 2)
            self.assertEqual(len(maze_receipts.verify_rows(plan, rows[:1], complete=False)), 1)
            for changed, error in ((rows[:1], "missing"),
                                   (rows + rows[:1], "duplicate"),
                                   ([{**rows[0], "layout_sha256": "c" * 64}, rows[1]], "provenance"),
                                   ([{**rows[0], "status": "error", "error": "retained"}, rows[1]], "failed")):
                with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                    validate_manifest(path, changed)
            changed_plan = copy.deepcopy(plan)
            changed_plan["environment"]["device"] = "different"
            with self.assertRaisesRegex(ValueError, "provenance"):
                maze_receipts.verify_rows(changed_plan, rows, complete=False)

    def test_tempo_rejects_duplicate_partitions_and_source_drift(self):
        baseline = {"seed": 0, "snr_db": 0, "method": "m", "record_type": "tempo_readout_only",
                    "window_ms": 100, "trials": 4, "correct": 3, "accuracy": .75}
        control = dict(baseline, method="control")
        second = [dict(row, seed=1) for row in (baseline, control)]
        rows = [baseline, control, *second]
        self.assertEqual(len(validate_rows(rows, None)[1]), 4)
        for bad, error in ((rows[1:], "missing"), (rows + [baseline], "duplicate"),
                           (rows + [dict(baseline, window_ms=333)], "mixed")):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                validate_rows(bad, None)
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "tempo.json"
            plan.write_text(json.dumps({"seeds": [0, 1], "snrs": [0], "methods": ["m", "control"]}))
            with self.assertRaisesRegex(ValueError, "missing"):
                validate_rows(rows[:2], plan)


if __name__ == "__main__":
    unittest.main()
