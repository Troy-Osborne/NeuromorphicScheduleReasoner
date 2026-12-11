import tempfile
from pathlib import Path
import unittest
from research import vps_parallel as P

class Tests(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(P.capacity(2,255,P.MIN_DISK),0)
        self.assertEqual(P.capacity(2,399,P.MIN_DISK),1)
        self.assertEqual(P.capacity(2,400,P.MIN_DISK),2)
        self.assertEqual(P.capacity(1,900,P.MIN_DISK),1)
        self.assertEqual(P.capacity(2,900,P.MIN_DISK-1),0)
    def test_catalog(self):
        self.assertEqual(len(P.jobs("smoke")),2)
        self.assertEqual(len(P.jobs("full")),4)
        self.assertEqual(len({x[0] for x in P.jobs("full")}),4)
        self.assertTrue(all(x[1] in P.TERMINALS for x in P.jobs("full")))
    def test_stop_marker(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/"runs"/"compiler";target.mkdir(parents=True)
            a={"compiler":{"phase":"run"}}
            P.stop_children(a,folder);self.assertFalse((target/"STOP").exists())
            (target/"manifest.json").write_text("{}")
            P.stop_children(a,folder);self.assertTrue((target/"STOP").exists())
    def test_variants(self):
        self.assertEqual([x[0] for x in P.jobs("full",21)],["compiler","generation-21","generation-22","generation-23"])
        with self.assertRaises(ValueError):P.jobs("full",998)
    def test_checkoff_history(self):
        from research import campaign_checkoff as H
        import json
        with tempfile.TemporaryDirectory() as d:
            parent=Path(d);old=parent/"old";target=old/"runs"/"generation-11"
            target.mkdir(parents=True);(old/"logs").mkdir()
            cfg=dict(schema="nsr.generational_research/1",seed=11,generations=1,source_sha256={"a":"1"})
            def write(p,v):p.write_text(json.dumps(v))
            write(target/"manifest.json",cfg)
            write(target/"generation-000.json",{"test":1})
            write(target/"final-evaluation.json",{"test":2})
            write(old/"logs"/"generation-11-verify.log",dict(state="complete",completed=1,planned=1))
            row=dict(state="verified",verification_exit_code=0,evidence_sha256=H.fingerprint(target,cfg))
            write(old/"status.json",dict(jobs={"generation-11":row}))
            self.assertEqual(H.prior(parent,parent/"new",cfg,"generation-11")["state"],"already_verified")
            self.assertEqual(H.prior(parent,parent/"new",dict(cfg,generations=2),"generation-11")["state"],"queued")
            self.assertEqual(H.prior(parent,parent/"new",dict(cfg,source_sha256={"a":"2"}),"generation-11")["state"],"review_required")
            write(target/"generation-000.json",{"changed":True})
            self.assertEqual(H.prior(parent,parent/"new",cfg,"generation-11")["state"],"review_required")
            row["state"]="partial";write(old/"status.json",dict(jobs={"generation-11":row}))
            self.assertEqual(H.prior(parent,parent/"new",cfg,"generation-11")["state"],"review_required")
if __name__=="__main__":unittest.main()
