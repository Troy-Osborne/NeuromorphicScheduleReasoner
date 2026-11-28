"""Focused tests of measurement correctness and independent probes."""
import math
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from symplectic_rf import MorphogeneticSubstrate, carrier_projection_ratio, CASTE_CON
from experiments.trial_state import independent_probe
from experiments.frequency_shift_task import measure_probe
from experiments.tempo_reference_baselines import make_signals, CLASSES_HZ, FS_HZ


def build():
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(max_nodes=3, seed_nodes=3, phasor_dim=32,
                                   resonant_band_hz=(45,54), n_anchors=2))
    for i,f in enumerate((45,54,45)):
        s._init_con_node(i,f)
    s.W[2,0] = 0.5
    s.G[2,0] = 0.4
    return s


def test_probe_timebase():
    # Capture actual stimulus passed into step_oscillators.
    class Probe:
        N = 1
        dt = 0.001
        device = torch.device("cpu")
        def __init__(self):
            self.x = torch.zeros(1)
            self.y = torch.zeros(1)
            self.omega = torch.tensor([2*math.pi*45/1000])
            self.alpha = torch.ones(1)
            self.caste = torch.full((1,), CASTE_CON)
            self.samples = []
            for name in ("demod_c","demod_s","ref_phase","x_history","I_history",
                         "phase_history","dev_tick_spike_ring","dev_tick_had_spike",
                         "refract_ticks","spike_ring","delivered_spikes","local_error","_err_accum"):
                setattr(self,name,torch.zeros(1))
        def __deepcopy__(self,memo):
            out = Probe()
            out.samples = self.samples
            return out
        def step_oscillators(self,drive):
            self.samples.append(drive)
    for target in (45, 54):
        for phase in (0.0, math.pi / 2):
            s = Probe()
            measure_probe(s, target, 1000, phase_offset=phase)
            peak = int(torch.fft.rfft(torch.tensor(s.samples)).abs().argmax())
            assert peak == target, (target, phase, peak)
            assert math.isclose(s.samples[0], 0.85 * math.sin(phase), abs_tol=1e-12)


def test_projection_tone_noise_and_silence():
    t = torch.arange(100,dtype=torch.float64)/1000
    w = torch.tensor([2*math.pi*45/1000]*4,dtype=torch.float64)
    tone = torch.sin(2*math.pi*45*t+0.7)
    off = torch.sin(2*math.pi*125*t)
    noise = torch.randn(100,generator=torch.Generator().manual_seed(17),dtype=torch.float64)
    x = torch.stack((tone,off,noise,torch.zeros_like(t)))
    out = carrier_projection_ratio(x,w,0.001)
    assert out[0] > 99 and out[1] < 0.1 and out[2] < 0.3 and out[3] == 0, out
    assert torch.allclose(out,carrier_projection_ratio(x*0.01,w,0.001),atol=1e-7)


def test_probe_independent_and_order_invariant():
    s = build()
    s.elig[2,0] = 0.7
    before = {k:v.clone() for k,v in vars(s).items() if torch.is_tensor(v)}
    a = measure_probe(s,45,200)
    b = measure_probe(s,54,200)
    assert b == measure_probe(s,54,200)
    assert a == measure_probe(s,45,200)
    for k,v in before.items():
        assert torch.equal(getattr(s,k),v), k
    trial = independent_probe(s)
    assert torch.equal(trial.G,s.G) and torch.equal(trial.elig,s.elig)
    trial.G.zero_()
    assert float(s.G[2,0]) > 0


def test_expected_noise_power():
    seed=7
    trials,window=128,333
    x,y=make_signals(trials,-10,window,torch.Generator().manual_seed(seed))
    gen=torch.Generator().manual_seed(seed)
    labels=torch.randint(0,len(CLASSES_HZ),(trials,),generator=gen)
    phases=2*math.pi*torch.rand(trials,generator=gen)
    time=torch.arange(window,dtype=torch.float32)/FS_HZ
    tone=torch.sin(2*math.pi*torch.tensor(CLASSES_HZ)[labels,None]*time+phases[:,None])
    assert torch.equal(y,labels)
    actual=10*math.log10(float(tone.square().mean()/(x-tone).square().mean()))
    assert abs(actual+10)<0.2, actual


if __name__ == "__main__":
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
