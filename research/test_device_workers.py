import hashlib
import io
import tempfile
from pathlib import Path
import unittest
import zipfile
from research import device_workers as D, adaptive_partial_campaign as A

class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.state=Path(self.tmp.name)/"state";D.init(self.state);self.creds={}
        for name in ("one","two"):
            p=Path(self.tmp.name)/(name+".json");D.enroll(self.state,name,p);self.creds[name]=D.parse(p.read_bytes())["token"]
        D.submit(self.state,2000,1)
    def ask(self,name,path,data,now,slot=1):
        return D.dispatch(self.state,path,name,self.creds[name],dict(sources=D.pins(),slot=slot,**data),now)
    def result(self,j):
        return dict(submission=dict(id=j["id"],fence=j["fence"],result=A.episode(j["seed"],j["size"],j["policy"])))
    def test_slots_replay_and_idempotence(self):
        x=self.ask("one","/lease",{},100)["job"]
        y=self.ask("one","/lease",{},100,2)["job"]
        z=self.ask("two","/lease",{},100)["job"]
        self.assertEqual(len({x["id"],y["id"],z["id"]}),3)
        self.assertEqual(x,self.ask("one","/lease",{},101)["job"])
        payload=self.result(x)
        with self.assertRaises(ValueError):self.ask("two","/result",payload,101)
        with self.assertRaises(ValueError):self.ask("one","/result",payload,101,2)
        self.assertFalse(self.ask("one","/result",payload,101)["duplicate"])
        self.assertTrue(self.ask("one","/result",payload,102)["duplicate"])
        self.assertEqual(D.evidence(self.state,x["id"])["result"],payload["submission"]["result"])
    def test_dropout_and_revoke(self):
        x=self.ask("one","/lease",{},100)["job"]
        y=self.ask("two","/lease",{},221)["job"]
        self.assertEqual(x["id"],y["id"]);self.assertNotEqual(x["fence"],y["fence"])
        with self.assertRaises(ValueError):self.ask("one","/result",self.result(x),222)
        D.revoke(self.state,"two")
        with self.assertRaises(ValueError):self.ask("two","/lease",{},222)
        z=self.ask("one","/lease",{},222)["job"];self.assertEqual(z["attempt"],3)
        with D.db(self.state) as c:D.expire(c,343)
        self.assertEqual(D.status(self.state)["counts"]["failed"],1)
    def test_tamper_and_pins(self):
        j=self.ask("one","/lease",{},100)["job"];p=self.result(j)
        p["submission"]["result"]["terminal"]="bad"
        with self.assertRaises(ValueError):self.ask("one","/result",p,101)
        with self.assertRaises(ValueError):D.dispatch(self.state,"/lease","one",self.creds["one"],dict(sources={},slot=1),101)
        self.assertEqual(D.submit(self.state,2000,1)["added"],0)
        with self.assertRaises(ValueError):D.submit(self.state,2000,2)
    def test_package(self):
        with zipfile.ZipFile(io.BytesIO(D.package())) as z:
            self.assertEqual(set(z.namelist()),set(D.FILES)|{"MANIFEST.json","start-worker.cmd","start-worker.sh","README.txt"})
            manifest=D.parse(z.read("MANIFEST.json"))
            self.assertEqual(manifest["sources"],D.pins())
            for name,digest in manifest["sources"].items():self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),digest)
if __name__=="__main__":unittest.main()
