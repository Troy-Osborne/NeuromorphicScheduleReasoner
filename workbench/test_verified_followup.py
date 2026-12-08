import copy
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from research import adaptive_partial_campaign as A
from research import verified_partial as V
from workbench import offline_frontier as F
from workbench import verified_followup as W

class VerificationTests(unittest.TestCase):
    def test_replay_and_forgery(self):
        for p in A.POLICIES:
            r=A.episode(200,6,p)
            self.assertEqual(V.verify(r)["terminal"],r["terminal"])
            self.assertTrue(r["events"])
            bad=copy.deepcopy(r)
            bad["events"][0]["observed"]^=1
            with self.assertRaises(ValueError): V.verify(bad)
            bad=copy.deepcopy(r);bad["terminal"]="unknown" if r["terminal"]!="unknown" else "entailed"
            with self.assertRaises(ValueError): V.verify(bad)
    def test_larger_models(self):
        for size in (16,32):
            V.verify(A.episode(201,size,"targeted"))
    @unittest.skipUnless(shutil.which("swipl"),"SWI-Prolog required")
    def test_followup(self):
        r=A.episode(200,32,"targeted")
        self.assertEqual(r["terminal"],"unknown")
        v=W.follow(r,3,time.monotonic()+30)
        self.assertLessEqual(len(v["events"]),3)
        self.assertLessEqual(v["remaining_unknown"],r["remaining_unknown"])
    @unittest.skipUnless(shutil.which("swipl"),"SWI-Prolog required")
    def test_persist(self):
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/"source";out=Path(t)/"derived"
            F.run(src,max_jobs=6,seconds=90)
            old=(src/"status.json").read_bytes()
            r=W.run(src,out,max_cases=6,seconds=90)
            self.assertEqual(r["verified_inputs"],6)
            self.assertEqual(r["followups"],r["unresolved_inputs"])
            self.assertEqual(old,(src/"status.json").read_bytes())
            with self.assertRaises(FileExistsError): W.run(src,out,max_cases=6,seconds=90)

if __name__=="__main__": unittest.main()
