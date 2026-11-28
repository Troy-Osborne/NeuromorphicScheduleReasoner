import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments.analyze_maze import paired_diff_ci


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


if __name__ == "__main__":
    unittest.main()
