import copy
import tempfile
import unittest
from pathlib import Path
from research import pretrained_network as P
from research import adapter_contract as A

def fixture():
    rows=[dict(x=-1,y=-1,label=0,split="teach"),dict(x=1,y=1,label=1,split="teach"),
          dict(x=1,y=-1,label=1,split="check")]
    a=dict(schema=P.SCHEMA,kind="ann_signed_rate_network",scope="learned_development_only",
        name="test",session=dict(version=1,seed=7,size=2,rows=rows),
        nodes=[dict(parents=[0],weights=[2],bias=0),dict(parents=[1],weights=[0],bias=0),
               dict(parents=[2,3],weights=[2,0],bias=0)],ticks=32,
        physical_status="unknown",execution_authority="none")
    a["metrics"]=P.metrics(a);return a

class Tests(unittest.TestCase):
    def test_store_replay(self):
        a=fixture();self.assertEqual(P.verify(a)["check"]["snn"],1)
        with tempfile.TemporaryDirectory() as t:
            path=P.import_asset(a,Path(t));self.assertEqual(path,P.import_asset(a,Path(t)))
            self.assertEqual(P.read_skill(path)["network"],a)
            p=P.probe(a);self.assertEqual(p["registry_entry"]["table"],[0,0,1,1])
            self.assertEqual(p["native_rf_status"],"not_converted")
    def test_tamper(self):
        a=fixture();a["metrics"]["check"]["snn"]=0
        with self.assertRaises(ValueError):P.verify(a)
        a=fixture();a["nodes"][0]["parents"]=[3]
        with self.assertRaises(ValueError):P.verify(a)
        a=fixture();a["execution_authority"]="live"
        with self.assertRaises(ValueError):P.verify(a)
if __name__=="__main__":unittest.main()
