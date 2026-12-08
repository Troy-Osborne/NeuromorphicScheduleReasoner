import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.request
from workbench import offline_frontier as F

@unittest.skipUnless(shutil.which("swipl"),"SWI-Prolog required")
class FrontierTests(unittest.TestCase):
    def test_policy_cost_and_initial_exploration(self):
        c=dict(size=6,probe_cost=10,cpu_cost=1,unresolved_cost=100,history=[])
        def pick(): return F.choose(c,time.monotonic()+10)["policy"]
        self.assertEqual(pick(),"targeted")
        for p,n in [("targeted",4),("random",2),("lexicographic",3)]:
            c["history"].append(dict(size=6,policy=p,probes=n,cpu_seconds=0.1,terminal="entailed"))
        self.assertEqual(pick(),"random")
        c["history"][1]["terminal"]="unknown"
        self.assertEqual(pick(),"lexicographic")
    def test_campaign_and_resume(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/"run"
            a=F.run(d,seconds=90,max_jobs=12)
            self.assertEqual(a["state"],"frontier_exhausted")
            self.assertEqual(a["completed"],12)
            self.assertEqual(F.run(d,seconds=90,max_jobs=12),a)
            self.assertEqual(len(list(d.glob("case-*.json"))),12)
            with self.assertRaises(ValueError): F.run(d,max_jobs=13)
    def test_interrupted_and_stop(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/"run";d.mkdir()
            cfg=F.config(2,1.,1.,10.)
            F.A.atomic(d/"manifest.json",cfg)
            (d/"STOP").touch()
            self.assertEqual(F.run(d,max_jobs=2)["state"],"operator_stop")
            F.A.atomic(d/"intent-000.json",{})
            self.assertEqual(F.run(d,max_jobs=2)["state"],"interrupted_dispatch_review")
    def test_native_http(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"status.json";path.write_text('{"state":"checkpoint"}')
            with socket.socket() as s:
                s.bind(("127.0.0.1",0));port=s.getsockname()[1]
            p=subprocess.Popen(["swipl","-q","-s",str(F.PL.with_name("frontier_http.pl")),
                "-g","frontier_http:cli","-t","halt","--",str(path),str(port)],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                url=f"http://127.0.0.1:{port}/status"
                for _ in range(50):
                    try:
                        with urllib.request.urlopen(url,timeout=1) as r:
                            self.assertEqual(json.load(r)["state"],"checkpoint")
                        break
                    except OSError: time.sleep(.1)
                else: self.fail("native HTTP never became ready")
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(urllib.request.Request(url,data=b"{}",method="POST"),timeout=2)
            finally:
                p.terminate();p.communicate(timeout=5)
if __name__=="__main__": unittest.main()
