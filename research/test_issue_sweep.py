import json
import math
from pathlib import Path
import tempfile
import unittest
from experiments import projection_audit as A
from research import public_snapshot as P

class Projection(unittest.TestCase):
    def test_reference(self):
        w=math.tau*45/1000
        self.assertEqual(A.reference([0]*100,w),0)
        self.assertEqual(A.reference([3]*100,w),0)
        self.assertEqual(A.reference([1],w),0)
        self.assertEqual(A.reference([1,-1],0),0)
        self.assertAlmostEqual(A.reference([math.sin(w*i+.2) for i in range(100)],w),100)
        self.assertLess(A.reference([math.sin(math.tau*85*i/1000) for i in range(333)],w),.1)
        with self.assertRaises(ValueError):A.reference([],w)
    def test_declared_grid(self):
        self.assertEqual(len(A.keys("smoke")),80)
        self.assertEqual(len(A.keys("full")),160)
        with self.assertRaises(ValueError):A.evaluate([],"smoke")

def fixture():
    return dict(schema="nsr.vps_fleet/1",scope="synthetic_development_only",physical_status="unknown",
        state="working",updated_at=100,counts=dict(queued=2,running=1,verified=4,failed=0),
        recent_jobs=[dict(id=19,state="verified",terminal="unknown",seed=123456789,secret="PRIVATE_TOKEN"),
            dict(id=20,state="verified",terminal="entailed")],
        workers=[dict(pid=9821,policy="<script>PRIVATE_TOKEN</script>")],
        revision="PRIVATE_REVISION",recent_submissions=[dict(detail="/private/PRIVATE_TOKEN")])

class Public(unittest.TestCase):
    def test_redaction(self):
        s=P.project(fixture(),110)
        self.assertEqual(s["activity_at_export"],"working")
        self.assertEqual(s["recent_verified_outcomes"],dict(entailed=1,contradicted=0,unknown=1))
        for token in ("PRIVATE_TOKEN","PRIVATE_REVISION","123456789","9821","<script","/private/"):
            self.assertNotIn(token,json.dumps(s)+P.render(s))
        self.assertEqual(P.project(fixture(),116)["activity_at_export"],"unknown")
        self.assertEqual(P.project(fixture(),99)["activity_at_export"],"unknown")
    def test_invalid_input(self):
        v=fixture();v["state"]="<script>bad</script>"
        with self.assertRaises(ValueError):P.project(v,110)
        v=fixture();v["counts"]["verified"]=True
        with self.assertRaises(ValueError):P.project(v,110)
        s=P.project(fixture(),110);s["arbitrary"]="<svg>"
        with self.assertRaises(ValueError):P.render(s)
    def test_consent_and_fresh_directory(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/"private.json";out=p/"public"
            src.write_text(json.dumps(fixture()))
            with self.assertRaises(ValueError):P.export(src,out,False)
            self.assertFalse(out.exists())
            P.export(src,out,True)
            self.assertEqual({f.name for f in out.iterdir()},{"index.html","status.json"})
            with self.assertRaises(FileExistsError):P.export(src,out,True)
if __name__=="__main__":unittest.main()
