import copy
import json
import tempfile
import unittest
from pathlib import Path
import composite_contract as C

ROOT=Path(__file__).parent

def sample(): return C.read(ROOT/'example_composite_contract.json')

class TestComposite(unittest.TestCase):
    def test_exact_and_obligations(self):
        r=C.execute(sample())
        self.assertTrue(r['prediction_matches'])
        self.assertEqual(r['dependent_inputs'],['a','b','n'])
        self.assertEqual(r['physical_status'],'unknown')
        self.assertEqual(len(r['unmet_physical_obligations']),8)
    def test_retain_counterexample(self):
        q=sample();q['expected_table'][14]^=1
        self.assertEqual(C.execute(q)['mismatch_indices'],[14])
    def test_reject_wrong_interface(self):
        q=sample();q['nodes'][0]['args'].pop()
        with self.assertRaises(ValueError): C.execute(q)
    def test_reject_cycle(self):
        q=sample();q['nodes'][0]['args'][0]={'out':'g'}
        with self.assertRaises(ValueError): C.execute(q)
    def test_arbitrary_function_and_order(self):
        q=sample();q['registry'][0]['table']=[1,1,0,1]
        q['nodes']=q['nodes'][:1];q['output']={'out':'g'}
        self.assertEqual(C.execute(q)['observed_table'],[1]*8+[0]*4+[1]*4)
    def test_obligations_are_not_trusted(self):
        q=sample();q['physical_obligations']=[]
        self.assertEqual(len(C.execute(q)['unmet_physical_obligations']),8)
    def test_duplicate_key_and_revision(self):
        q=sample();q['registry'].append(copy.deepcopy(q['registry'][0]))
        with self.assertRaises(ValueError): C.execute(q)
        q=sample();q['nodes'][0]['key']='unknown'
        with self.assertRaises(ValueError): C.execute(q)
    def test_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out.json';C.run(ROOT/'example_composite_contract.json',out)
            first=out.read_bytes()
            with self.assertRaises(FileExistsError): C.run(ROOT/'example_composite_contract.json',out)
            self.assertEqual(first,out.read_bytes())

if __name__=='__main__': unittest.main()
