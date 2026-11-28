import hashlib
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments.analyze_maze import paired_diff_ci, validate_manifest


def episode(arm, seed, success):
    return dict(arm=arm, layout_id="L", seed=seed, success=success, decisions=1,
                collisions=0, no_action_count=0)


class MazePairingTests(unittest.TestCase):
    def test_complete_pairs(self):
        rows = [episode("a", 1, True), episode("a", 2, False),
                episode("b", 2, False), episode("b", 1, False)]
        result = paired_diff_ci(rows, "a", "b", random.Random(0))
        self.assertEqual(result["pairs"], 2)
        self.assertEqual(result["difference"], 0.5)

    def test_invalid_pairs_rejected_before_output(self):
        base = [episode("a", 1, True), episode("b", 1, False)]
        for extra, message in [(episode("a", 1, False), "duplicate"),
                               (episode("b", 2, False), "unmatched")]:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as tmp:
                rows = base + [extra]
                with self.assertRaisesRegex(ValueError, message):
                    paired_diff_ci(rows, "a", "b", random.Random(0))
                source = Path(tmp) / "episodes.jsonl"
                source.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
                proc = subprocess.run([sys.executable, ROOT / "experiments/analyze_maze.py", source],
                                      capture_output=True, text=True)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(message, proc.stderr)
                self.assertEqual(proc.stdout, "")
                self.assertFalse(source.with_suffix(".analysis.json").exists())

    def test_manifest_cli(self):
        plan = {"arms": ["a", "b"], "layout_ids": ["L"], "seeds": [1, 2]}
        complete = [episode(arm, seed, False) for arm in plan["arms"] for seed in plan["seeds"]]
        cases = [(complete, None), (complete[::2], "missing"), (complete[:2], "missing"),
                 (complete + [episode("a", 3, False)], "unexpected"), ([], "missing")]
        for rows, error in cases:
            with self.subTest(rows=rows), tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / "run.jsonl"
                manifest = Path(tmp) / "plan.json"
                source.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
                manifest.write_text(json.dumps(plan), encoding="utf-8")
                cmd = [sys.executable, ROOT / "experiments/analyze_maze.py", source]
                proc = subprocess.run(cmd + ["--manifest", manifest], capture_output=True, text=True)
                summary = source.with_suffix(".analysis.json")
                if error:
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn(error, proc.stderr)
                    self.assertFalse(summary.exists())
                else:
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    coverage = json.loads(summary.read_text())["coverage"]
                    self.assertEqual(coverage["episodes"], 4)
                    self.assertEqual(coverage["manifest_sha256"], hashlib.sha256(manifest.read_bytes()).hexdigest())
                    subprocess.run(cmd, check=True, capture_output=True)
                    self.assertEqual(json.loads(summary.read_text())["coverage"]["mode"], "observed_only")

    def test_manifest_rejects_ambiguous_axes_and_keys(self):
        plan = {"arms": ["a"], "layout_ids": ["L"], "seeds": [1]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.json"
            for seeds in ([], [1, 1], [True], ["1"]):
                path.write_text(json.dumps(dict(plan, seeds=seeds)))
                with self.subTest(seeds=seeds), self.assertRaises(ValueError):
                    validate_manifest(path, [])
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "invalid episode key"):
                validate_manifest(path, [episode("a", True, False)])


if __name__ == "__main__":
    unittest.main()
