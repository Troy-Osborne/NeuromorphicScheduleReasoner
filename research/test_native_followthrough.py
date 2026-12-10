import copy
from pathlib import Path
import tempfile
import unittest
from contextlib import closing
from supervisor import evidence_ledger as E
from research import native_followthrough as F

ART=F.ROOT/"experiments/results/functional_discovery_shadow_c06_v3.json"


class FollowthroughTests(unittest.TestCase):
    def test_plan_replay_and_bounds(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/"evidence.sqlite";folder=Path(t)/"round"
            with closing(E.connect(db)) as c: E.ingest(c,ART)
            s=F.snapshot(db)
            p=F.prepare(db,folder,1)
            self.assertEqual(F.load(folder),(s,p))
            self.assertEqual(len(p["jobs"]),1)
            self.assertEqual(p["jobs"][0]["protocol"],"discovery")
            self.assertEqual(len(p["selected"][0]["seeds"]),2)
            self.assertFalse(set(p["selected"][0]["seeds"]) & {v for c in s["cells"] for v in c["scope"]["context"]["seeds"]})
            self.assertEqual(F.snapshot(db),s)
            self.assertEqual(p["physical_status"],"unknown")
            with self.assertRaises(ValueError): F.build(s,5)
            with self.assertRaises(FileExistsError): F.prepare(db,folder,1)
            changed=copy.deepcopy(p); changed["selected"][0]["seeds"]=[1,2]
            (folder/"proposal.json").write_text(E.canonical(changed))
            with self.assertRaises(ValueError): F.load(folder)

    def test_counterexample_preserved(self):
        original=[dict(artifact_sha256="a",cell_id="b",status="observed_zero",arm="live",input=[0,1],kind="independent_confirmation")]
        new=[dict(cell_id="c",scope=dict(arm="live",input=[0,1]),status="mixed",counts=[1,1])]
        self.assertEqual(F.compare(original,new)[0]["outcome"],"counterexample")
        original[0]["status"]="mixed"; self.assertEqual(F.compare(original,new)[0]["outcome"],"mixed_recurs")
        new[0]["status"]="observed_one"; self.assertEqual(F.compare(original,new)[0]["outcome"],"mixed_not_reproduced")


if __name__=="__main__": unittest.main()
