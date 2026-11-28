import copy
import unittest
from pathlib import Path
import torch
import physical_or_v1 as P
from shadow_state import ShadowSnapshot

class Tests(unittest.TestCase):
    def setUp(self): self.q=P.C.read(Path(__file__).with_name('example_or3.json'))
    def test_compile(self):
        slots,edges,cut=P.compile_graph(self.q,('g1',1))
        self.assertEqual(cut,(4,5,'g1',1)); self.assertEqual(len(edges),4)
        s,_=P.build(slots,edges,'fixed8',0)
        self.assertEqual(s.W[5,4].item(),8);self.assertEqual(s.sensory_mask.tolist(),[True]*4+[False]*2)
    def test_reject_unsupported(self):
        for edit in ('table','constant','duplicate','wrong_prediction'):
            q=copy.deepcopy(self.q)
            if edit=='table': q['registry'][0]['table']=[0,0,0,1]
            elif edit=='constant': q['nodes'][0]['args'][0]={'const':0}
            elif edit=='duplicate': q['nodes'][0]['args'][0]={'input':'b'}
            else: q['expected_table'][0]=1
            with self.assertRaises(ValueError): P.compile_graph(q,('g1',1))
        with self.assertRaises(ValueError): P.compile_graph(self.q,('g1',0))
    def test_actual_cut_and_matched_state(self):
        slots,edges,cut=P.compile_graph(self.q,('g1',1));s,gain=P.build(slots,edges,'fixed8',0)
        snap=ShadowSnapshot(s)
        def remove(t): t.W[5,4]=0.;t.G[5,4]=0.;t.elig[5,4]=0.
        def work(t): return P.measure(t,(1,0,0,0),[.85]*4,[0.]*4,edges,gain)
        live,lr=snap.execute(lambda t:None,work);ab,ar=snap.execute(remove,work)
        self.assertEqual(lr['initial_state'],ar['initial_state']);self.assertEqual(lr['initial_rng'],ar['initial_rng'])
        self.assertNotEqual(lr['intervention_state'],ar['intervention_state'])
        self.assertEqual(live['counts'][:5],ab['counts'][:5]);self.assertEqual(ab['counts'][5],0)
        self.assertGreaterEqual(live['counts'][5],P.MIN_SPIKES)
        self.assertEqual((live,lr),snap.execute(lambda t:None,work))

if __name__=='__main__':
    torch.set_num_threads(1);unittest.main()
