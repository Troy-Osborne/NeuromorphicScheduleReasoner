import copy
import unittest
from modal.partial_composite import assess, observe, bounds
from research.partial_probe_benchmark import fixture, run
from modal import composite_contract as C

class PartialTests(unittest.TestCase):
    def test_sound_and_monotonic(self):
        for seed in range(8):
            oracle, partial, rows = fixture(seed)
            expected = C.execute(oracle)["observed_table"]
            result = assess(partial, rows)
            for i,row in enumerate(result["rows"]):
                self.assertIn(expected[i],row["possible"])
            for p in result["probes"][:1]:
                key,i=p["key"],p["row"]
                bit=next(e["table"][i] for e in oracle["registry"] if e["key"]==key)
                revised=assess(observe(partial,key,i,bit),rows)
                for old,new in zip(result["rows"],revised["rows"]):
                    self.assertLessEqual(set(new["possible"]),set(old["possible"]))
            self.assertEqual(result["execution_authority"],"none")
    def test_large_unknown_is_conservative(self):
        oracle, partial, _=fixture(2)
        for e in partial["registry"]:
            e["table"]=[None]*4
        sets,method=bounds(partial)
        self.assertEqual(method,"conservative_set_propagation")
        for i,bit in enumerate(C.execute(oracle)["observed_table"]):
            self.assertIn(bit,sets[i])
    def test_contradiction(self):
        oracle,_,_=fixture(1)
        oracle["expected_table"][0]^=1
        self.assertEqual(assess(oracle,[0])["verdict"],"contradicted")
    def test_early_entailment(self):
        oracle,partial,_=fixture(0)
        partial["output"]={"const":0}
        partial["expected_table"]=[0]*16
        result=assess(partial)
        self.assertEqual(result["verdict"],"entailed")
        self.assertGreater(result["unknown_component_rows"],0)
        self.assertEqual(result["physical_status"],"unknown")
    def test_observation_cannot_overwrite(self):
        oracle,_,_=fixture(0)
        with self.assertRaises(ValueError):
            observe(oracle,"and",0,1)
    def test_benchmark(self):
        result=run(3)
        self.assertEqual(result["false_entailments"],0)
        self.assertEqual(len(result["records"]),6)

if __name__=="__main__":
    unittest.main()
