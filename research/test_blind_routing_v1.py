import unittest
import torch
import blind_routing_v1 as R
from shadow_state import ShadowSnapshot

class Tests(unittest.TestCase):
    def setUp(self): self.s=R.build(0)
    def test_missing_versus_unreachable(self):
        inv=R.inventory(self.s,R.blind_route(self.s,'anchors'))
        self.assertEqual(inv,[dict(present=1,reachable=1)]+[dict(present=1,reachable=0)]*3)
        self.s.alpha[8]=0
        self.assertEqual(R.inventory(self.s,R.blind_route(self.s,'anchors'))[-1],dict(present=0,reachable=0))
    def test_fixed_union_and_oracle(self):
        self.assertEqual(R.blind_route(self.s,'fixed_union').tolist(),[True]*5+[False]*4)
        self.assertTrue(all(x['reachable']==1 for x in R.inventory(self.s,R.blind_route(self.s,'fixed_union'))))
        self.assertFalse(torch.equal(R.oracle_route(self.s,0),R.oracle_route(self.s,1)))
        with self.assertRaises(ValueError): R.blind_route(self.s,'oracle_target')
    def test_same_waveform_independent_of_evaluation_label(self):
        snap=ShadowSnapshot(self.s);wave=.05*torch.sin(2*torch.pi*54*torch.arange(333)/1000)
        results=[]
        for label in range(4):
            route=R.blind_route(self.s,'fixed_union')
            results.append(snap.execute(lambda t:None,lambda t:R.probe(t,wave,route)))
        self.assertTrue(all(x==results[0] for x in results))

if __name__=='__main__':
    torch.set_num_threads(1);unittest.main()
