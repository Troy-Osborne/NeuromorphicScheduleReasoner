import random
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import torch
from symplectic_rf import MorphogeneticSubstrate
from shadow_state import ShadowSnapshot, fingerprint, state_hash, rng_state


def baseline():
    random.seed(11); np.random.seed(12); torch.manual_seed(13)
    s = MorphogeneticSubstrate(dict(max_nodes=6, phasor_dim=32, seed_nodes=3,
        resonant_band_hz=(45,54), max_axonal_delay_ms=3, delay_mutation_ms=1,
        input_routing='anchors', snr_mode='projection_input'))
    for i in range(3): s._init_con_node(i,45.)
    s.sensory_mask[:2] = True
    s.W[2,0] = 2.; s.W[2,1] = 2.; s.G[s.W!=0] = .5
    s.node_delay[0] = 2
    for i in range(180): s.step_oscillators(torch.tensor([.85,.4,0.,0.,0.,0.]))
    return s


def work(s):
    # Real stochastic developmental operation; forced rather than a claim that
    # the growth gate autonomously selects it.
    s._fork_node(2,3,3.)
    counts=torch.zeros(s.N,dtype=torch.int64)
    for _ in range(40):
        counts += s.step_oscillators(torch.rand(s.N)).long()
    return counts.tolist(),random.random(),float(np.random.random())


def noop(s): pass

def cut(s): s.W[2,0]=0.;s.G[2,0]=0.;s.elig[2,0]=0.


class TestShadow(unittest.TestCase):
    def test_exact_reordered_stochastic_replay(self):
        s=baseline(); snap=ShadowSnapshot(s); before=state_hash(s)
        a=snap.execute(noop,work); b=snap.execute(cut,work)
        self.assertEqual(b,snap.execute(cut,work)); self.assertEqual(a,snap.execute(noop,work))
        self.assertEqual(a[1]['initial_state'],b[1]['initial_state'])
        self.assertEqual(a[1]['initial_rng'],b[1]['initial_rng'])
        self.assertNotEqual(a[1]['intervention_state'],b[1]['intervention_state'])
        self.assertEqual(a[1]['intervention_rng'],b[1]['intervention_rng'])
        self.assertNotEqual(a[1]['final_state'],b[1]['final_state'])
        self.assertEqual(state_hash(s),before)
    def test_nonzero_fast_state_retained(self):
        s=baseline(); snap=ShadowSnapshot(s)
        self.assertTrue(bool(s.x.abs().sum()>0)); self.assertTrue(bool(s.I_history.abs().sum()>0))
        with snap.branch() as t:
            self.assertEqual(state_hash(t),state_hash(s))
            for name in ('G','elig','spike_ring','x','I_history','node_delay'):
                self.assertTrue(torch.equal(getattr(t,name),getattr(s,name)),name)
            t.G.zero_();t.cfg['max_nodes']=100
        self.assertEqual(state_hash(s),snap.state_sha256)
    def test_rng_restore_even_on_error(self):
        s=baseline(); snap=ShadowSnapshot(s)
        torch.rand(5);random.random();np.random.random()
        before=fingerprint(rng_state())
        with self.assertRaises(RuntimeError):
            with snap.branch():
                torch.rand(4);random.random();np.random.random();raise RuntimeError('failure')
        self.assertEqual(fingerprint(rng_state()),before)
        snap.execute(noop,work)
        self.assertEqual(fingerprint(rng_state()),before)
    def test_hash_mutations(self):
        s=baseline(); old=state_hash(s)
        s.elig[2,0]+=.1;self.assertNotEqual(state_hash(s),old)
        old=state_hash(s);s.ring_head=(s.ring_head+1)%s.delay_len;self.assertNotEqual(state_hash(s),old)
        old=state_hash(s);s.cfg['new']=1;self.assertNotEqual(state_hash(s),old)
    def test_unsupported_state_fails_closed(self):
        s=baseline();s.callback=lambda:None
        with self.assertRaises(TypeError): ShadowSnapshot(s)
    def test_storage_alias_hash(self):
        t=torch.arange(4.);a={'x':t,'y':t.view(4)}
        b={'x':t.clone(),'y':t.clone()}
        self.assertNotEqual(fingerprint(a),fingerprint(b))
    def test_snapshot_tamper(self):
        snap=ShadowSnapshot(baseline());snap._baseline.W.zero_()
        with self.assertRaises(ValueError):
            with snap.branch(): pass

if __name__=='__main__':
    torch.set_num_threads(1);unittest.main()
