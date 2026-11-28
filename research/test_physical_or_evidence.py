"""Adversarial checks on a real, locally generated smoke artifact."""
import copy
import json
import unittest
from pathlib import Path
import torch
import physical_or_v1 as P
import physical_or_evidence as V


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        q=P.C.read(Path(__file__).with_name('example_or3.json'))
        cls.raw=json.loads(json.dumps(P.screen(q,('g1',1),['fixed8'],'smoke'),allow_nan=False))

    def test_complete_grid(self):
        r=V.verify(self.raw)
        self.assertEqual((r['trials'],r['matched_pairs'],r['replays']),(32,16,2))
        self.assertEqual(r['physical_status'],'provisional_development_only')

    def test_duplicate_and_missing(self):
        for duplicate in (False,True):
            d=copy.deepcopy(self.raw)
            d['trials'].pop()
            if duplicate: d['trials'].append(d['trials'][0])
            with self.assertRaises(ValueError): V.verify(d)

    def test_forged_prediction(self):
        d=copy.deepcopy(self.raw);d['trials'][0]['observed']^=1
        with self.assertRaises(ValueError): V.verify(d)

    def test_unmatched_rng_and_replay(self):
        d=copy.deepcopy(self.raw)
        d['trials'][1]['state']['initial_rng']='a'*64
        d['trials'][1]['state']['intervention_rng']='a'*64
        with self.assertRaises(ValueError): V.verify(d)
        d=copy.deepcopy(self.raw);d['replays'].pop()
        with self.assertRaises(ValueError): V.verify(d)

    def test_source_and_topology(self):
        d=copy.deepcopy(self.raw);d['source_sha256']['symplectic_rf.py']='a'*64
        with self.assertRaises(ValueError): V.verify(d)
        d=copy.deepcopy(self.raw);d['edges'][0][0]=3
        with self.assertRaises(ValueError): V.verify(d)


if __name__=='__main__': unittest.main()
