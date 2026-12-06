import copy
import tempfile
import unittest
from pathlib import Path
from research import adapter_contract as a


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.m=dict(schema=a.MANIFEST,project="example",revision="git:abc",
                    capabilities=[dict(id="probe",description="Probe",max_seconds=60,
                    max_memory_mib=512,max_artifact_bytes=4096)],
                    ports=[dict(id="sensor",direction="input",encoding="float",shape=[],
                    unit="normalized",clock="simulation_tick",missing="explicit_null")])
        self.q=dict(schema=a.REQUEST,request_id="r1",manifest_sha256=a.content_id(self.m),
                    capability="probe",seed=1,parameters={},limits=dict(seconds=30,memory_mib=256,artifact_bytes=2048))
        self.r=dict(schema=a.RESULT,request_id="r1",request_sha256=a.content_id(self.q),
                    status="complete",scientific_status="counterexample",artifacts=[
                    dict(path="out/data.json",sha256="a"*64,bytes=100,media_type="application/json")],detail=None)

    def test_valid_counterexample(self):
        self.assertEqual(a.result(self.m,self.q,self.r),self.r)

    def test_unknown_capability_and_budget_rejected(self):
        q=copy.deepcopy(self.q); q["capability"]="shell"
        with self.assertRaises(ValueError): a.request(self.m,q)
        q=copy.deepcopy(self.q); q["limits"]["seconds"]=61
        with self.assertRaises(ValueError): a.request(self.m,q)

    def test_paths_and_status(self):
        for path in ("../x","/x","C:/x","x\\y","x//y"):
            r=copy.deepcopy(self.r); r["artifacts"][0]["path"]=path
            with self.assertRaises(ValueError): a.result(self.m,self.q,r)
        r=copy.deepcopy(self.r); r["status"]="failed"
        with self.assertRaises(ValueError): a.result(self.m,self.q,r)

    def test_duplicate_json_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.json"; p.write_text('{"x":1,"x":2}')
            with self.assertRaises(ValueError): a.read(p)
