import copy
import hashlib
import random
import unittest
from collections import defaultdict, Counter
from workbench import handoff_verify as V


def fixture():
    p=dict(schema='nsr.workbench.mix/1',question='fixture',selectors=['real.multiply','quaternion.multiply','sedenion.inverse'],rounds=2,shuffle_seed=17)
    rng=random.Random(17);schedule=[]
    for _ in range(2):
        block=p['selectors'].copy();rng.shuffle(block);schedule+=block
    counts=defaultdict(Counter);cases=[];offset=Counter()
    for i,s in enumerate(schedule,1):
        kind,op=s.split('.');e=None
        if i<=4:
            case=offset[s]*7+V.OPS.index(op);offset[s]+=1;e=V.expected(kind,case)
        counts[s]['pending' if e is None else {True:'true',False:'false',None:'unknown'}[e['box']]]+=1
        cases.append(dict(ordinal=i,selector=s,result_id=i if e else None,evidence=e))
    return dict(schema='nsr.campaign_handoff/1',source_sha256=V.PIN,plan=p,plan_id=hashlib.sha256(V.canonical(p).encode()).hexdigest(),budget=6,completed=4,cases=cases,outcomes_by_selector={k:dict(v) for k,v in counts.items()},review_note='')


class Tests(unittest.TestCase):
    def test_basis_products(self):
        self.assertEqual(V.product([0,1],[0,1]),[-1,0])
        self.assertEqual(V.product([0,1,0,0],[0,0,1,0]),[0,0,0,1])
        self.assertEqual(V.product([0,0,1,0],[0,1,0,0]),[0,0,0,-1])
        for n in (2,4,8,16):
            for i in range(1,n):
                x=[int(k==i) for k in range(n)]
                self.assertEqual(V.product(x,x),[-1]+[0]*(n-1))
    def test_undefined_inverse(self):
        e=V.expected('real',12)
        self.assertIsNone(e['box']);self.assertIsNone(e['diamond'])
        self.assertIsNone(e['world_values']['reference'])
    def test_partial_campaign(self):
        r=V.verify(fixture());self.assertEqual((r['completed'],r['pending']),(4,2));self.assertEqual(r['physical_status'],'unknown')
    def test_forgery(self):
        for case in ('pin','plan','schedule','value','modal','count','duplicate','missing','selector','bool'):
            d=fixture();e=d['cases'][0]['evidence']
            if case=='pin': d['source_sha256']='0'*64
            elif case=='plan': d['plan']['question']='different'
            elif case=='schedule': d['cases'][0]['ordinal']=2
            elif case=='value': e['world_values']['reference']=['999']
            elif case=='modal': e['diamond']=not e['diamond']
            elif case=='count': d['completed']=3
            elif case=='duplicate': d['cases'][1]['result_id']=d['cases'][0]['result_id']
            elif case=='missing': d['cases'].pop()
            elif case=='selector': e['task']='octonion'
            else: e['case']=True
            with self.subTest(case=case),self.assertRaises(ValueError): V.verify(d)
    def test_json(self):
        for raw in (b'{"a":1,"a":2}',b'{"x":NaN}',b'{"x":1e999}'):
            with self.assertRaises(ValueError): V.decode(raw)

if __name__=='__main__': unittest.main()
