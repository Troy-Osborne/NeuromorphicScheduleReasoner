import copy
import unittest
from research import context_switch_evidence as V

def epoch(bit, start='a', end='b'):
    return dict(start=start*64,end=end*64,rng_start='c'*64,rng_end='c'*64,
                bins=[0]*4+[2*bit]*4)

def fixture():
    # Hand-authored exact reference, not neural evidence.
    rows=[]
    for s,t,p in V.keys():
        i=2*p[0]+p[1]
        a,b=(int(V.TABLES['c03'][V.AMPS.index(x)][i]) for x in (s,t))
        rows.append(dict(source=s,target=t,input=list(p),
                         continuous=[epoch(a),epoch(b,'b','d'),epoch(a,'d','e')],
                         reset=epoch(b)))
    return dict(schema='nsr.context_switch/1',candidate='c03',seed=9,
                manifest_sha256='fixture',rows=rows,replay=copy.deepcopy(rows[0]))

class EvidenceTests(unittest.TestCase):
    def test_reference(self):
        r=V.verify(fixture(),'c03',9,'fixture')
        self.assertEqual((r['endpoint_matches'],r['reset_matches'],r['return_matches']),(36,36,36))
        self.assertEqual(r['physical_status'],'unknown')

    def test_scientific_failure_retained(self):
        d=fixture()
        d['rows'][1]['continuous'][1]['bins']=[100]*8
        self.assertEqual(V.verify(d,'c03',9,'fixture')['endpoint_matches'],35)

    def test_broken_continuity(self):
        d=fixture()
        d['rows'][1]['continuous'][1]['start']='f'*64
        with self.assertRaises(ValueError):
            V.verify(d,'c03',9,'fixture')

    def test_replay_and_coverage(self):
        for mutate in (lambda d:d['rows'].pop(),lambda d:d['replay']['continuous'][2]['bins'].__setitem__(0,1)):
            d=fixture(); mutate(d)
            with self.assertRaises(ValueError):
                V.verify(d,'c03',9,'fixture')

if __name__=='__main__':
    unittest.main()
