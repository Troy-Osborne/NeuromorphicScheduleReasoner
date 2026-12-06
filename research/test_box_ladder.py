import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from research import box_ladder as lab


def fixture(width, seed, amplitude, mode, expected):
    records = {}
    for key in expected:
        bits, arm = key.split("-")
        upstream = any(c == "1" for c in bits[:-1])
        output = bits[-1] == "1" or (arm == "live" and upstream)
        count = 8 * int(output)
        records[key] = dict(output_count=count, output_bit=int(output), recovery=[0],
                            clamp_ticks=[0], counts=[8 * int(upstream), count])
    return dict(measurements=records)


class LadderTests(unittest.TestCase):
    def test_full_grid_and_resume(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            context = (0,.85,"fixed8")
            result = lab.ladder(folder, context, fixture)
            self.assertEqual(result["status"], "four_input_grid_passed")
            self.assertEqual(result, lab.ladder(folder, context, None))
            lab.freeze(folder/"manifest.json", {"schema":"nsr.black_box_ladder/1", "contexts":[context]})
            lab.archive(folder)
            self.assertEqual(lab.verify_return(folder/"return.zip")["completed_contexts"], 1)
            with zipfile.ZipFile(folder/"return.zip") as archive:
                grid = json.loads(archive.read(result["last"]+"-prediction.json"))
                self.assertEqual(len(grid), 32)
                self.assertEqual(grid["1000-cut"]["bit"], 0)
                self.assertEqual(grid["1000-live"]["bit"], 1)
            path = folder/(result["last"]+".json")
            path.write_text(path.read_text().replace('"output_count": 8', '"output_count": 7'))
            with self.assertRaisesRegex(ValueError, "Damaged"):
                lab.ladder(folder, context, None)

    def test_extra_effect_blocks_recursion_even_with_correct_bits(self):
        def drift(width, *args):
            data = fixture(width, *args)
            if width == 3:
                data["measurements"]["111-live"]["output_count"] += 3
                data["measurements"]["111-live"]["counts"][-1] += 3
            return data
        with tempfile.TemporaryDirectory() as name:
            result = lab.ladder(Path(name), (0,.85,"fixed8"), drift)
            self.assertEqual(result["first"]["reasons"], ["output_count"])
            self.assertFalse(list(Path(name).glob("*4in*")))
            folder = Path(name)
            lab.cross_seed_revision(folder, (0,.85,"fixed8"), result)
            for seed, simulator, status in ((1,drift,"matched"), (2,fixture,"counterexample")):
                lab.cross_seed_revision(folder, (seed,.85,"fixed8"),
                                        lab.ladder(folder, (seed,.85,"fixed8"), simulator))
                record = json.loads((folder/f"revision-a0.85-fixed8-seed{seed}.json").read_bytes())
                self.assertEqual(record["status"], status)

    def test_predicted_response_is_learned(self):
        primitive = {bits+"-live": {"output_count": 9 if bits=="11" else 0}
                     for bits in lab.rows(2)}
        panel = lab.predictions(3, primitive, primitive)
        self.assertEqual(panel["101-live"]["bit"], 0)
        self.assertEqual(panel["111-live"]["count"], 9)
        self.assertEqual(panel["111-cut"]["count"], 0)
