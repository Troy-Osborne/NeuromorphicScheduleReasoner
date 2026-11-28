import copy
import itertools
import tempfile
import unittest
from pathlib import Path
import composite_contract as C
import composite_synthesis as S

ROOT=Path(__file__).parent


def sample(): return C.read(ROOT/'example_synthesis.json')


class SynthesisTests(unittest.TestCase):
    def test_two_or_minimal(self):
        q=sample();r=S.synthesize(q)
        self.assertEqual(r['status'],'found')
        self.assertEqual(r['node_count'],2)
        self.assertEqual(r['physical_status'],'unknown')
        self.assertEqual(len(r['validation_obligations']),8)
        self.assertTrue(C.execute(r['candidate'])['prediction_matches'])
        q['max_nodes']=1
        self.assertEqual(S.synthesize(q)['status'],'not_found_within_bound')

    def test_no_false_impossibility(self):
        q=sample();q['max_evaluations']=1
        self.assertEqual(S.synthesize(q)['status'],'budget_exhausted')

    def test_no_hidden_inputs_or_constants(self):
        q=sample();q['inputs']=['a','b'];q['max_nodes']=3
        self.assertEqual(S.synthesize(q)['status'],'not_found_within_bound')
        q['target']=[0]*16;q['inputs']=[]
        self.assertEqual(S.synthesize(q)['status'],'not_found_within_bound')
        q['allow_constants']=True
        self.assertEqual(S.synthesize(q)['node_count'],0)

    def test_zero_cost_and_nullary(self):
        q=sample();q['target']=[r[0] for r in C.DOMAIN];q['max_nodes']=0
        self.assertEqual(S.synthesize(q)['node_count'],0)
        q['registry']=[dict(key='zero',arity=0,table=[0])];q['inputs']=[]
        q['target']=[0]*16;q['max_nodes']=1
        self.assertEqual(S.synthesize(q)['node_count'],1)

    def test_ordered_noncommutative_gate(self):
        q=sample();q['registry']=[dict(key='implies',arity=2,table=[1,1,0,1])]
        q['target']=[int(not r[1] or r[0]) for r in C.DOMAIN]
        self.assertEqual(S.synthesize(q)['candidate']['nodes'][0]['args'],[{'input':'b'},{'input':'a'}])

    def test_arbitrary_tables_against_reference(self):
        q=sample();q['inputs']=['a','b'];q['max_nodes']=1
        for t in itertools.product((0,1),repeat=4):
            q['registry']=[dict(key='arbitrary',arity=2,table=list(t))]
            q['target']=[t[2*r[0]+r[1]] for r in C.DOMAIN]
            r=S.synthesize(q)
            self.assertTrue(C.execute(r['candidate'])['prediction_matches'])

    def test_nand_only_xor(self):
        q=sample();q.update(registry=[dict(key='nand',arity=2,table=[1,1,1,0])],
                            target=[r[0]^r[1] for r in C.DOMAIN],inputs=['a','b'],
                            max_nodes=3,max_evaluations=50000)
        self.assertEqual(S.synthesize(q)['status'],'not_found_within_bound')
        q['max_nodes']=4;r=S.synthesize(q)
        self.assertEqual(r['node_count'],4)
        self.assertTrue(C.execute(r['candidate'])['prediction_matches'])

    def test_determinism_and_invalid_requests(self):
        q=sample();self.assertEqual(S.synthesize(q),S.synthesize(q))
        for k,v in [('inputs',['a','a']),('allow_constants',1),('max_nodes',7),('max_evaluations',0)]:
            bad=copy.deepcopy(q);bad[k]=v
            with self.assertRaises(ValueError): S.synthesize(bad)

    def test_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'out.json';S.run(ROOT/'example_synthesis.json',p);first=p.read_bytes()
            with self.assertRaises(FileExistsError): S.run(ROOT/'example_synthesis.json',p)
            self.assertEqual(first,p.read_bytes())


if __name__=='__main__': unittest.main()
