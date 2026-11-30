import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
import zipfile
from unittest.mock import patch
from experiments import experiment_batch as B
from workbench import campaign_journal as J, campaign_process as C, overnight_session as N


class JournalTests(unittest.TestCase):
    def test_chain_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with B.lock(root):
                j=J.Journal(root);j.add({"event":"a"});j.add({"event":"b"});j.export()
                self.assertEqual(len(J.Journal(root).records),2)
                p=root/"events/00000001.json";v=B.read(p);v["event"]={"event":"changed"};J.atomic(p,v,replace=True)
                with self.assertRaises(ValueError):J.Journal(root)

    def test_torn_pending_file_not_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);j=J.Journal(root);j.add({"event":"a"})
            (j.folder/".pending-crash").write_text("{")
            self.assertEqual(len(J.Journal(root).records),1)

    def test_replay_requires_matching_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=J.Journal(Path(tmp));j.add({"event":"freeze"})
            j.add(dict(event="intent",unit="a",id="one"))
            j.add(dict(event="outcome",unit="a",intent="wrong",status="complete"))
            with self.assertRaises(ValueError):N.replay(j,[{"id":"a"}])


class RecoveryTests(unittest.TestCase):
    def test_budget_resume_does_not_repeat_completed_preflight(self):
        units=[dict(id="a",kind="preflight",argv=["a"],timeout=1),
               dict(id="b",kind="preflight",argv=["b"],timeout=1)]
        with tempfile.TemporaryDirectory() as tmp, patch.object(N.O,"load_plans",return_value={}), \
             patch.object(N,"units",return_value=units),patch.object(N,"fingerprint",return_value={"revision":"abc"}), \
             patch.object(N.S,"checkout",return_value="abc"):
            root=Path(tmp)/"night";calls=[]
            def command(argv,root,log,timeout,env):
                calls.append(argv[0]);log.write_text("ok")
                return dict(status="complete",exit=0,elapsed_seconds=1)
            with patch.object(N.C,"run",side_effect=command),patch.object(N.O,"admit",side_effect=[True,False]):
                a=N.execute(root,1)
            self.assertEqual(a["completed"],1);self.assertEqual(a["reason"],"budget_stop")
            with patch.object(N.C,"run",side_effect=command),patch.object(N.O,"admit",return_value=True):
                b=N.execute(root,1,resume=True)
            self.assertEqual(b["completed"],2);self.assertEqual(calls,["a","b"])
            self.assertEqual(N.inspect(root)["completed"],2)
            (root/"logs"/next(e["log"] for e in J.Journal(root).events() if e["event"]=="outcome")).write_text("changed")
            with self.assertRaises(ValueError):N.execute(root,1,resume=True)

    def test_interrupted_requires_explicit_confirmation(self):
        unit=dict(id="a",kind="preflight",argv=["a"],timeout=1)
        with tempfile.TemporaryDirectory() as tmp,patch.object(N.O,"load_plans",return_value={}), \
             patch.object(N,"units",return_value=[unit]),patch.object(N,"fingerprint",return_value={"revision":"abc"}), \
             patch.object(N.S,"checkout",return_value="abc"),patch.object(N.O,"admit",return_value=True):
            root=Path(tmp)/"night"
            with patch.object(N.C,"run",side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):N.execute(root,1)
            with patch.object(N.C,"run") as cmd:
                result=N.execute(root,1,resume=True)
                cmd.assert_not_called();self.assertEqual(result["reason"],"confirm_interrupted")
            def command(argv,root,log,timeout,env):
                log.write_text("ok");return dict(status="complete",exit=0,elapsed_seconds=1)
            with patch.object(N.C,"run",side_effect=command):
                result=N.execute(root,1,resume=True,confirm_interrupted=True)
            self.assertEqual(result["completed"],1)

    def test_recover_verified_native_outcome_without_rerun(self):
        unit=dict(id="discovery-c00",kind="discovery",job={"id":"x"},candidate="c00",timeout=1)
        details=dict(artifact="discovery/x/result.json",sha256="abc",classification="constant",scope="development_observation",
                     observations=[dict(id="c00",stable_rows=[dict(a=a,b=b,y=0) for a in (0,1) for b in (0,1)],
                                        intervention_changes={k:dict(n=24,unpaired=0,changed_bits=0) for k in ("remove_a","remove_b","disconnect")})])
        with tempfile.TemporaryDirectory() as tmp,patch.object(N.O,"load_plans",return_value={}), \
             patch.object(N,"units",return_value=[unit]),patch.object(N,"fingerprint",return_value={"revision":"abc"}), \
             patch.object(N.S,"checkout",return_value="abc"),patch.object(N.O,"admit",return_value=True):
            root=Path(tmp)/"night";root.mkdir()
            j=J.Journal(root);j.add(dict(event="freeze",fingerprint={"revision":"abc"},units=[unit]))
            j.add(dict(event="intent",unit=unit["id"],id="interrupted"))
            with patch.object(N,"receipt_state",return_value=("complete",details)),patch.object(N.C,"run") as cmd:
                a=N.execute(root,1,resume=True);cmd.assert_not_called()
                self.assertEqual(a["completed"],1)
                self.assertEqual(a["classification_counts"],{"constant":1})
                with patch.object(N,"receipt_state",return_value=("complete",dict(details,sha256="changed"))):
                    with self.assertRaises(ValueError):N.execute(root,1,resume=True)

    def test_export_preserves_partial_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"night";root.mkdir()
            j=J.Journal(root);j.add(dict(event="freeze",units=[]))
            target=Path(tmp)/"night.zip";manifest=N.export(root,target)
            with zipfile.ZipFile(target) as z:
                self.assertEqual(set(z.namelist()),set(manifest["files"])|{"export-manifest.json"})
                for name,h in manifest["files"].items():
                    import hashlib
                    self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),h)
            with self.assertRaises(FileExistsError):N.export(root,target)

    def test_failed_stops_resume(self):
        unit=dict(id="a",kind="preflight",argv=["a"],timeout=1)
        with tempfile.TemporaryDirectory() as tmp,patch.object(N.O,"load_plans",return_value={}), \
             patch.object(N,"units",return_value=[unit]),patch.object(N,"fingerprint",return_value={"revision":"abc"}), \
             patch.object(N.S,"checkout",return_value="abc"),patch.object(N.O,"admit",return_value=True):
            root=Path(tmp)/"night"
            def command(argv,root,log,timeout,env):
                log.write_text("failed");return dict(status="failed",exit=1,elapsed_seconds=1)
            with patch.object(N.C,"run",side_effect=command):N.execute(root,1)
            with patch.object(N.C,"run") as cmd:
                a=N.execute(root,1,resume=True,confirm_interrupted=True);cmd.assert_not_called()
            self.assertEqual(a["reason"],"review_failed_job")


class ProcessTests(unittest.TestCase):
    def test_simple_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=C.run([sys.executable,"-c","print('contained')"],N.S.ROOT,Path(tmp)/"log",15)
            self.assertEqual(result["status"],"complete")
            self.assertIn("contained",(Path(tmp)/"log").read_text())

    def test_timeout_kills_descendant(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);marker=root/"late"
            child="import time; from pathlib import Path; time.sleep(6); Path("+repr(str(marker))+").write_text('escaped')"
            parent="import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',"+repr(child)+"]); print('spawned',flush=True); time.sleep(30)"
            result=C.run([sys.executable,"-c",parent],N.S.ROOT,root/"log",3)
            self.assertEqual(result["status"],"timeout")
            self.assertIn("spawned",(root/"log").read_text())
            time.sleep(6)
            self.assertFalse(marker.exists())


if __name__=="__main__":unittest.main()
