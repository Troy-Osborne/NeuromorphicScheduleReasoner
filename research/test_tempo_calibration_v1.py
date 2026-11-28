import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import torch
import tempo_calibration_v1 as T

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.data=T.run()
    def test_calibration_and_coverage(self):
        rows=T.verify(self.data)
        self.assertEqual(len(rows),48)
        self.assertLess(max(abs(r['realised']-r['snr']) for r in rows),.25)
    def test_tamper(self):
        for field in ('missing','duplicate','power','majority','accuracy','pin'):
            d=copy.deepcopy(self.data);r=d['rows'][0]
            if field=='missing': d['rows'].pop()
            elif field=='duplicate': d['rows'].append(r)
            elif field=='power': r['noise_power'][0]*=2
            elif field=='majority': r['majority_label']=(r['majority_label']+1)%4
            elif field=='accuracy': r['methods']['goertzel']['correct']=-1
            else: d['source_sha256']['symplectic_rf.py']='0'*64
            with self.assertRaises(ValueError): T.verify(d)
    def test_actual_readout_uses_training_majority(self):
        # Opposing train/test distributions, mock only costly feature extraction.
        R=T.M.R; y=torch.tensor([0,0,0,1,2,3,3,3]);x=torch.zeros(8,100)
        def respond(s,z):
            a=torch.zeros(len(z),4);return a,a,a
        def fit(a,b,c): return torch.zeros(len(c),dtype=torch.long),1.
        with patch.multiple(R,N_TRAIN=4,N_TEST=4,WINDOW_MS=100,make_signals=lambda *a:(x,y),respond=respond,fit_readout=fit):
            s=SimpleNamespace(caste=torch.tensor([T.M.CASTE_CON]),alpha=torch.ones(1))
            row=next(r for r in R.evaluate(0,0.,s) if r['method']=='majority_class')
            self.assertEqual(row['correct'],0)
            self.assertEqual(row['majority_accuracy'],0.)

if __name__=='__main__': unittest.main()
