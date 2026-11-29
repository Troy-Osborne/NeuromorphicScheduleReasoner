"""Focused, cheap checks of the exact fork-decision trace and spectral metric."""
import math
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import torch
from symplectic_rf import MorphogeneticSubstrate, carrier_projection_ratio, CASTE_CON
from experiments.fork_gate_diagnostic import instrument_fork_gate, count_forks


def forced(seed=7, trace=False, threshold=3.0):
    torch.manual_seed(seed)
    s = MorphogeneticSubstrate(dict(max_nodes=6, seed_nodes=1, phasor_dim=32,
        resonant_band_hz=(45, 54), onset_mode='zgate', node_warmup_ticks=0,
        fork_offsets_hz=(3., 6., 9.), max_forks_per_tick=3,
        growth_snr_threshold=threshold, snr_mode='projection_input'))
    s._init_con_node(0, 45.)
    s.energy[0] = 10.
    s.node_age[0] = 3
    def metrics(_):
        s.onset_confirmed[0] = True
        z = torch.zeros(s.N)
        v = z.clone(); v[0] = 4.
        a = z.clone(); a[0] = 1.
        return dict(beta1=z, r2=z, accel=z, snr=v, sensory_plv=a,
                    prev=a, conf_trend=z, onset_z=v, onset_confirmed=a)
    s._compute_dev_tick_metrics = metrics
    if trace:
        instrument_fork_gate(s)
    return s


def test_exact_trace_and_multi_child_count():
    s = forced(trace=True)
    _, gates, children = s.step_metabolism_and_rewrites(0., 0.)
    assert gates == 1 and children == 3
    assert count_forks(s.fork_gate_rows) == dict(parent_events=1, offspring=3)
    r = s.fork_gate_rows[0]
    assert r['fork_candidate'] and r['onset_confirmed'] and r['first_failed_gate'] is None
    assert r['energy_at_gate'] > 9 and float(s.energy[0]) < 2
    assert r['refractory_ticks'] == 0 and int(s.refract_ticks[0]) > 0
    assert [e['target'] for e in r['fork_events']] == [1, 2, 3]
    assert s._last_fork_gate['ranked'] == [0]
    s.onset_confirmed[0] = False
    assert bool(s._last_fork_gate['state']['onset_confirmed'][0])



def test_lineage_changes_when_a_fork_reuses_a_pruned_slot():
    s = forced(trace=True)
    s.step_metabolism_and_rewrites(0., 0.)
    first = s.fork_events_this_tick[0]["child_lineage_id"]
    # Let the engine prune the first child, then force the same parent to fork.
    s.energy[1], s.alpha[1], s.refract_ticks[1] = 0., .075, 0
    s.step_metabolism_and_rewrites(0., 0.)
    assert s.fork_lifecycle_this_tick["killed"] == [{"slot": 1, "lineage_id": first}]
    s.energy[0], s.refract_ticks[0] = 10., 0
    s.step_metabolism_and_rewrites(0., 0.)
    reused = s.fork_events_this_tick[0]
    assert reused["target"] == 1 and reused["child_lineage_id"] != first
    assert reused["parent_lineage_id"] == "0@0"


def test_instrumentation_rng_and_state_parity():
    a = forced(); ar = a.step_metabolism_and_rewrites(0., 0.); rng = torch.random.get_rng_state().clone()
    b = forced(trace=True); br = b.step_metabolism_and_rewrites(0., 0.)
    assert ar[1:] == br[1:] and torch.equal(rng, torch.random.get_rng_state())
    for k, v in vars(a).items():
        if torch.is_tensor(v):
            assert torch.equal(v, getattr(b, k)), k



def test_vectorized_and_standalone_onset_transitions():
    from onset_detectors import Cusum, ZGate

    samples = [.1] * 10 + [.107] * 3 + [.15] * 8 + [.1] * 6
    for mode, standalone in (("zgate", ZGate(K=4, z_on=3., warmup=10, sigma_min=.01)),
                             ("cusum", Cusum(h=12., k=1., warmup=10, sigma_min=.01))):
        substrate = MorphogeneticSubstrate(dict(max_nodes=2, seed_nodes=1, phasor_dim=32,
            resonant_band_hz=(45, 54), onset_mode=mode, node_warmup_ticks=0, onset_k=4,
            onset_baseline_ticks=10, onset_sigma_abs=.01, onset_sigma_rel=0, onset_z_clip=100.))
        substrate._init_con_node(0, 45.)
        expected, observed = [], []
        for value in samples:
            substrate._update_onset(torch.tensor([value, value]))
            expected.append(standalone.step(value))
            observed.append(bool(substrate.onset_confirmed[0]))
            assert not substrate.onset_confirmed[1]
        assert any(expected)
        differences = [i for i, (a, b) in enumerate(zip(expected, observed)) if a != b]
        # The vector baseline continues its early cumulative update after
        # warm-up. On this input the CUSUM crosses one tick later.
        assert differences == ([] if mode == "zgate" else [16])
        assert observed[17]


def test_threshold_is_strict_and_trace_agrees():
    s = forced(trace=True, threshold=4.)
    _, gates, children = s.step_metabolism_and_rewrites(0., 0.)
    assert gates == children == 0
    r = s.fork_gate_rows[0]
    assert not r['snr_pass'] and r['first_failed_gate'] == 'SNR'
    assert r['snr_threshold'] == 4.


def test_input_projection_is_not_state_projection():
    s = forced()
    t = torch.arange(s.SNR_win, dtype=torch.float32) * s.dt
    s.I_history[0] = torch.sin(2*math.pi*45*t+.4)
    s.x_history[0] = torch.sin(2*math.pi*125*t)
    assert float(s._snr()[0]) > 99
    s.snr_mode = 'projection'
    assert float(s._snr()[0]) < .1
    s.I_history.zero_(); s.snr_mode = 'projection_input'
    assert float(s._snr()[0]) == 0
    try:
        forced(threshold=float('nan'))
    except ValueError:
        pass
    else:
        raise AssertionError('nonfinite threshold accepted')


if __name__ == '__main__':
    import testkit
    torch.set_num_threads(1)
    sys.exit(testkit.run(testkit.discover(globals())))
