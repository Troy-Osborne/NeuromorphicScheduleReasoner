import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from supervisor import evidence_ledger as E

ROOT=Path(__file__).resolve().parents[1]
ART=ROOT/"experiments/results/functional_discovery_shadow_c06_v3.json"

class LedgerTests(unittest.TestCase):
    def test_real_record_idempotent_and_reject_mutated(self):
        with tempfile.TemporaryDirectory() as t:
            db=E.connect(Path(t)/"evidence.sqlite")
            try:
                a=E.ingest(db,ART);self.assertTrue(a["inserted"])
                s=E.snapshot(db);self.assertEqual(len(s["cells"]),a["cells"])
                self.assertGreater(a["cells"],0)
                self.assertFalse(E.ingest(db,ART)["inserted"])
                self.assertEqual(E.snapshot(db),s)
                raw=json.loads(ART.read_text())
                trial=raw["candidates"][0]["trials"][0]
                trial["y"]^=1
                p=Path(t)/"modified.json";p.write_text(json.dumps(raw))
                with self.assertRaises(ValueError): E.ingest(db,p)
                self.assertEqual(E.snapshot(db),s)
                self.assertTrue(all(c["review_status"]=="unreviewed" and c["physical_status"]=="unknown" for c in s["cells"]))
                if shutil.which("swipl"):
                    result=subprocess.run(["swipl","-q","-s",str(ROOT/"supervisor/evidence_obligations.pl"),
                       "-g","evidence_obligations:cli","-t","halt"],input=json.dumps(s),
                       text=True,capture_output=True,check=True,timeout=20)
                    o=json.loads(result.stdout)
                    self.assertEqual(len(o["obligations"]),a["cells"])
                    self.assertEqual(o["execution_authority"],"none")
            finally: db.close()
    def test_mixed_context_not_collapsed(self):
        # Synthetic unit fixture at the verified projection boundary.
        r=dict(schema="nsr.discovery_trials/1",artifact_sha256="a"*64,
               sources={},context={"seeds":[1,2]},trials=[])
        for amp in (.3,.6):
            for seed in (1,2):
                r["trials"].append(dict(candidate="c",weights=[1,2],trial=dict(
                    seed=seed,amplitude=amp,arm="live",a=0,b=0,y=int(amp==.6 and seed==2))))
        cells=E.project(r)
        self.assertEqual({c["status"] for c in cells},{"observed_zero","mixed"})
        self.assertEqual(len({c["cell_id"] for c in cells}),2)
        bad=copy.deepcopy(r);bad["trials"].append(bad["trials"][0])
        with self.assertRaises(ValueError): E.project(bad)

if __name__=="__main__": unittest.main()
