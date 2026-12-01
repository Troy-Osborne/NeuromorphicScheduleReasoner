import copy
from pathlib import Path
import unittest
from compiler import model as M, planner as P, verifier as V
from modal.composite_contract import read

EXAMPLE=Path(__file__).with_name("example_temporal_request.json")


def reseal(m):
    m["id"]=M.digest({k:v for k,v in m.items() if k!="id"})
    return m


class TemporalTests(unittest.TestCase):
    def setUp(self):
        self.spec=read(EXAMPLE)
        self.manifest=P.compile_schedule(self.spec)

    def test_recursive_parity_and_resource_reuse(self):
        result=V.verify(self.manifest)
        self.assertEqual([x["output"] for x in result["rows"]],self.spec["route"]["expected_table"])
        self.assertEqual(len(self.manifest["graph"]["nodes"]),6)
        self.assertTrue(any(len(n["lineage"])>=3 for n in self.manifest["graph"]["nodes"]))
        self.assertEqual(result["peak_compute_slots"],2)
        self.assertEqual(result["permanent_compute_slots"],12)
        self.assertFalse(result["permanent_fits_capacity"])
        self.assertEqual(result["result_at"],18)
        self.assertEqual(result["physical_status"],"unknown")
        self.assertGreater(result["intermediate_bit_ticks"],0)
        self.assertEqual(P.compile_schedule(self.spec),self.manifest)

    def test_capacity_storage_ttl_deadline(self):
        for key,value in (("capacity",1),("storage_capacity",1),("deadline",17)):
            s=copy.deepcopy(self.spec);s[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):P.compile_schedule(s)
        s=copy.deepcopy(self.spec);s["timing"]["ttl"]=1
        with self.assertRaises(ValueError):P.compile_schedule(s)

    def test_resealed_invalid_schedule_rejected(self):
        for key,value in (("release",1),("store_until",3),("ready",2),("construct",True)):
            m=copy.deepcopy(self.manifest);m["stages"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):V.verify(reseal(m))
        m=copy.deepcopy(self.manifest);m["stages"][1]=copy.deepcopy(m["stages"][0])
        with self.assertRaises(ValueError):V.verify(reseal(m))

    def test_resealed_graph_or_target_change_rejected(self):
        m=copy.deepcopy(self.manifest);m["graph"]["nodes"][0]["table"][0]^=1
        with self.assertRaises(ValueError):V.verify(reseal(m))
        m=copy.deepcopy(self.manifest);m["sources"]["model.py"]="x"
        with self.assertRaises(ValueError):V.verify(reseal(m))
        s=copy.deepcopy(self.spec);s["route"]["expected_table"][0]^=1
        with self.assertRaises(ValueError):P.compile_schedule(s)

    def test_binding_before_ready_even_with_capacity(self):
        m=copy.deepcopy(self.manifest)
        m["spec"]["capacity"]=12;m["spec_sha256"]=M.digest(m["spec"])
        s=m["stages"][1]
        for k in ("construct","execute","finish","ready","release"):s[k]-=2
        with self.assertRaisesRegex(ValueError,"Read before ready"):V.verify(reseal(m))

    def test_known_key_cannot_relabel_another_table(self):
        s=copy.deepcopy(self.spec)
        s["route"]["registry"][0]["table"]=[0]*16;s["route"]["expected_table"]=[0]*16
        with self.assertRaisesRegex(ValueError,"Known library key"):P.compile_schedule(s)

    def test_external_output(self):
        s=copy.deepcopy(self.spec);r=s["route"];r["registry"]=[];r["nodes"]=[]
        r["output"]={"input":"a"};r["expected_table"]=[i//8 for i in range(16)]
        v=V.verify(P.compile_schedule(s))
        self.assertEqual(v["result_at"],0);self.assertEqual(v["peak_compute_slots"],0)


if __name__=="__main__":unittest.main()
