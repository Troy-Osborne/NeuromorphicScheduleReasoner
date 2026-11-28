import tempfile
import unittest
from pathlib import Path
import composite_contract as C
import composite_synthesis as S
import counterfactual_planner as P

ROOT=Path(__file__).parent

def sample(): return C.read(ROOT/'example_composite_contract.json')

class CounterfactualTests(unittest.TestCase):
    def test_variants_and_distinct_fork_identity(self):
        r=P.plan(sample());self.assertEqual(r['variant_count'],12)
        fork=next(v for v in r['variants'] if v['action']['kind']=='fork_reroute')
        self.assertEqual(fork['changed_rows'],[])
        self.assertEqual(len(fork['graph']['nodes']),3)
        a=fork['action'];self.assertNotEqual(a['parent'],a['child'])
        h=next(n for n in fork['graph']['nodes'] if n['id']=='h')
        self.assertEqual(h['args'][0],{'out':a['child']})
        self.assertEqual(h['args'][1],{'input':'n'})
        self.assertTrue(any(0 in g and fork['id'] in g for g in r['equivalent_groups']))
    def test_clamp_not_disconnect(self):
        r=P.plan(sample());v=next(v for v in r['variants'] if v['action']==dict(kind='clamp_binding',target='h',port=0,source={'out':'g'},bit=0))
        self.assertEqual(v['table'],[0]*16)
        self.assertEqual(v['physical_status'],'unknown')
    def test_substitution(self):
        r=P.plan(sample());v=next(v for v in r['variants'] if v['action']['kind']=='substitute' and v['action']['target']=='g')
        self.assertEqual(v['table'],[a*b*n for a,b,n,e in C.DOMAIN])
    def test_rows_separate_every_distinct_pair(self):
        r=P.plan(sample());self.assertEqual(r['remaining_distinguishable_pairs'],0)
        for i,a in enumerate(r['variants']):
            for b in r['variants'][i+1:]:
                self.assertEqual(a['table']!=b['table'],any(a['table'][x['row']]!=b['table'][x['row']] for x in r['row_plan']))
    def test_explicit_budget_exhaustion(self):
        r=P.plan(sample(),2,0)
        self.assertEqual(r['variant_status'],'variant_budget_exhausted')
        self.assertEqual(r['row_status'],'row_budget_exhausted')
        self.assertEqual(r['attempted_variants'],12)
        self.assertGreater(r['remaining_distinguishable_pairs'],0)
    def test_reject_incorrect_baseline_and_negative_witness(self):
        q=sample();q['expected_table'][0]^=1
        with self.assertRaises(ValueError): P.plan(q)
        with self.assertRaises(ValueError): P.plan({'schema':'nsr.composite_synthesis_result/1','status':'budget_exhausted'})
    def test_from_synthesis(self):
        q=C.read(ROOT/'example_synthesis.json');r=S.synthesize(q)
        r['schema']='nsr.composite_synthesis_result/1'
        self.assertEqual(P.plan(r)['baseline'],r['candidate'])
    def test_exclusive_output_and_determinism(self):
        self.assertEqual(P.plan(sample()),P.plan(sample()))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.json';P.run(ROOT/'example_composite_contract.json',p);raw=p.read_bytes()
            with self.assertRaises(FileExistsError): P.run(ROOT/'example_composite_contract.json',p)
            self.assertEqual(raw,p.read_bytes())

if __name__=='__main__': unittest.main()
