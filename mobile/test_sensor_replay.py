import json
import random
import tempfile
import unittest
from pathlib import Path
import sensor_replay as S

NAME='Test Accelerometer'


def sample(v): return json.dumps({NAME:{'values':[0,0,v]}},indent=2)


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/'capture.jsonl'
    def capture(self, vals):
        return S.capture([sample(v) for v in vals],self.p,NAME,100,len(vals),'synthetic')
    def test_chunk_boundaries_and_unicode(self):
        raw=' \n'+sample(9.8)+sample(10.1)+'\n'
        self.assertEqual([S.vector(x,NAME)[2] for x in S.objects(iter(raw))],[9.8,10.1])
        data='{"é":{"values":[1,2,3]}}'.encode()
        class Stream:
            def __init__(self): self.i=iter(data)
            def read1(self,n): return bytes([v]) if (v:=next(self.i,None)) is not None else b''
        self.assertEqual(list(S.objects(S.chunks(Stream()))),[{'é':{'values':[1,2,3]}}])
    def test_malformed_json(self):
        for text in ('{"a":1','{}junk','{"x":1,"x":2}','{"x":NaN}','[]'):
            with self.assertRaises(ValueError): list(S.objects([text]))
        with self.assertRaises(ValueError): list(S.objects(['{'+' '*20],10))
    def test_bad_vectors(self):
        for vals in ([1,2],[True,2,3],[1,2,float('inf')],[1,'2',3]):
            with self.assertRaises(ValueError): S.vector({NAME:{'values':vals}},NAME)
        with self.assertRaises(ValueError): S.vector({'other':{'values':[1,2,3]}},NAME)
    def test_exclusive_and_complete(self):
        self.capture([9.8]*10); raw=self.p.read_bytes()
        self.assertEqual(len(S.load_capture(self.p)[1]),10)
        with self.assertRaises(FileExistsError): self.capture([9.8]*10)
        self.assertEqual(self.p.read_bytes(),raw)
    def test_partial_retained_but_rejected(self):
        with self.assertRaises(ValueError): S.capture([sample(9.8)],self.p,NAME,100,2,'short')
        self.assertEqual(json.loads(self.p.read_text().splitlines()[-1])['status'],'incomplete')
        with self.assertRaises(ValueError): S.load_capture(self.p)
    def test_tamper_rejected(self):
        self.capture([9.8]*10)
        rows=[json.loads(l) for l in self.p.read_text().splitlines()];rows[2]['values']=[1,2,3]
        self.p.write_text('\n'.join(json.dumps(r) for r in rows))
        with self.assertRaises(ValueError): S.load_capture(self.p)
    def test_frozen_reference_and_labels(self):
        rng=random.Random(7)
        self.capture([9.8+rng.gauss(0,.05)+(1.5 if i>=300 else 0) for i in range(400)])
        r=S.replay(self.p,100,100,300)
        self.assertLess(abs(r['frozen_magnitude_reference']-9.8),.03)
        for v in r['results'].values():
            self.assertIsNotNone(v['delay_samples']);self.assertLess(v['delay_samples'],10)
            self.assertEqual(v['labelled_quiet_samples'],100)
        self.assertIsNone(S.replay(self.p)['results']['zgate']['labelled_quiet_alarm_samples'])
        with self.assertRaises(ValueError): S.replay(self.p,100,100,199)
    def test_quiet_counts_and_no_claim_of_hardware_time(self):
        self.capture([9.8]*400);r=S.replay(self.p,100,100,quiet=True)
        self.assertEqual(r['capture']['time_basis'],'reader_receipt_not_hardware_timestamp')
        for v in r['results'].values():
            self.assertEqual(v['labelled_quiet_samples'],200)
            self.assertEqual(v['labelled_quiet_alarm_samples'],0)

if __name__=='__main__': unittest.main()
