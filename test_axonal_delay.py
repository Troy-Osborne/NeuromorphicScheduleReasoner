"""Axonal-delay gate tests for symplectic_rf.py (module note 10). Run: python test_axonal_delay.py

Gate criteria (from README, Gate A follow-up):
  G1  zero delays reproduce instantaneous propagation exactly (bit-identical dynamics, forks included);
  G2  a spike from source j is delivered exactly node_delay[j] ticks later, and nowhere else;
  G3  a motif whose delays compensate its internal lag produces coincident arrivals at the target on every
      repetition; uncompensated and random-delay controls do not (matched vs control coincidence);
  G4  forks inherit the parent's delay within the mutation bound and clamp to [0, max];
  G5  fork and kill clear the source's spike ring, so no in-flight spike survives slot reuse.
"""
import math
import torch
from pathlib import Path
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON

BASE = dict(max_nodes=256, phasor_dim=4096, seed_nodes=24, resonant_band_hz=(42, 48),
            max_bridge_latency_ms=35, macro_clones=3, initial_energy_budget=19.0,
            verified_test_set='temporal_hold_suite_v1', verification_tolerance=0.05,
            telemetry_mode='lazy_provenance')

A, B, T = 0, 1, 2  # first CON nodes (anchors under the default layout); all are CON


def build(seed=0, **extra):
    torch.manual_seed(seed)
    s = MorphogeneticSubstrate(dict(BASE, **extra))
    s.instantiate_macro_clones(3, 8)
    return s


def test_default_config_has_no_delay_buffer():
    """Without delay keys the buffer is a single slot and every delay is zero (old behaviour)."""
    s = build()
    assert s.delay_len == 1, s.delay_len
    assert s.spike_ring.shape == (s.N, 1)
    assert int(s.node_delay.abs().sum()) == 0


def test_g1_zero_delay_is_bit_identical_to_instantaneous():
    """G1: a ring of length 6 with all delays zero must reproduce the no-buffer run exactly,
    including metabolism-driven forks (the RNG stream must also be unchanged)."""
    runs = []
    for extra in ({}, {'max_axonal_delay_ms': 5}):
        s = build(seed=0, **extra)
        for step in range(1500):
            s.step_oscillators(0.85 * math.sin(2 * math.pi * 45.0 * step * s.dt))
            if (step + 1) % 100 == 0:
                s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
                s._err_accum.zero_(); s._err_count = 0
        runs.append(s)
    a, b = runs
    assert torch.equal(a.x, b.x), "x diverged with zero delays"
    assert torch.equal(a.y, b.y), "y diverged with zero delays"
    assert torch.equal(a.I_history, b.I_history), "synaptic input diverged with zero delays"
    assert torch.equal(a.alpha, b.alpha) and torch.equal(a.caste, b.caste), "topology diverged with zero delays"


def _force_spike(s, idx):
    """Drive a CON node over threshold for exactly the next tick (deterministic spike injection)."""
    s.y[idx] = float(s.thresh[idx]) + 1.0


def test_g2_delivery_latency_is_exact():
    """G2: a spike from A with node_delay[A]=7 is delivered at t0+7 and nowhere else."""
    s = build(max_axonal_delay_ms=10)
    s.node_delay[A] = 7
    t0, seen = 10, []
    for t in range(40):
        if t == t0:
            _force_spike(s, A)
        s.step_oscillators(0.0)
        if s.delivered_spikes[A].item() > 0:
            seen.append(t)
    assert seen == [t0 + 7], f"A's spike delivered at ticks {seen}, expected [{t0 + 7}]"


def _motif(s, dA, dB, reps, lag=5, period=60):
    """Repeat the motif: A fires at t0, B fires at t0+lag. Returns (coincident ticks, peak I at target)."""
    s.node_delay[A] = dA
    s.node_delay[B] = dB
    s.x.zero_(); s.y.zero_(); s.spike_ring.zero_(); s.I_history.zero_(); s.ring_head = 0
    coincidences, peak = 0, 0.0
    for t in range(reps * period + 30):
        k, phase = divmod(t, period)
        if k < reps and phase == 0:
            _force_spike(s, A)
        if k < reps and phase == lag:
            _force_spike(s, B)
        s.step_oscillators(0.0)
        d = s.delivered_spikes
        if d[A].item() > 0 and d[B].item() > 0:
            coincidences += 1
        peak = max(peak, float(s.I_history[T, -1]))
    return coincidences, peak


def _wired_target(s):
    """Target T listens to A and B with equal weight; the rest of the network is silenced."""
    s.W.zero_(); s.G.zero_()
    s.W[T, A] = 0.1
    s.W[T, B] = 0.1


def test_g3_matched_delays_coincide_and_controls_do_not():
    """G3: A leads B by lag=5 ms. Matched delays (dA = dB + lag) make the two spikes arrive together on
    every repetition, and the summed target input doubles. Uncompensated delays (dA == dB) never coincide."""
    lag, reps = 5, 10
    s = build(max_axonal_delay_ms=20)
    _wired_target(s)
    matched_n, matched_peak = _motif(s, dA=8, dB=3, reps=reps, lag=lag)
    control_n, control_peak = _motif(s, dA=3, dB=3, reps=reps, lag=lag)
    assert matched_n == reps, f"matched motif coincided {matched_n}/{reps} times"
    assert control_n == 0, f"uncompensated control coincided {control_n} times"
    assert matched_peak > 0 and control_peak > 0, "target received no input"
    ratio = matched_peak / control_peak
    assert abs(ratio - 2.0) < 1e-3, f"coincident peak should be 2x a single arrival, got {ratio:.4f}"


def test_g3b_random_fixed_delay_control_rarely_coincides():
    """G3b: the benchmark control is a fixed random delay per source. Over random (dA, dB) draws the
    motif should line up only when dA - dB == lag, a few percent of draws, far below matched's 100%."""
    lag = 5
    s = build(max_axonal_delay_ms=20)
    _wired_target(s)
    g = torch.Generator().manual_seed(1234)
    draws = 60
    hits = 0
    for _ in range(draws):
        dA, dB = (int(v) for v in torch.randint(0, 21, (2,), generator=g).tolist())
        n, _ = _motif(s, dA, dB, reps=1, lag=lag)
        hits += int(n > 0)
    frac = hits / draws
    assert frac < 0.25, f"random-delay control coincided in {frac:.2f} of draws; matched is 1.00"


def test_g4_fork_inherits_delay_without_mutation():
    s = build(max_axonal_delay_ms=20, delay_mutation_ms=0)
    s.node_delay[A] = 6
    s._fork_node(A, 30)
    assert int(s.node_delay[30]) == 6, f"child delay {int(s.node_delay[30])}, expected 6"


def test_g4_fork_mutation_is_bounded_and_clamped():
    s = build(max_axonal_delay_ms=20, delay_mutation_ms=2)
    s.node_delay[A] = 6
    kids = []
    for _ in range(60):
        s._fork_node(A, 30)
        kids.append(int(s.node_delay[30]))
    assert min(kids) >= 4 and max(kids) <= 8, f"mutations escaped [4, 8]: {min(kids)}..{max(kids)}"
    assert len(set(kids)) > 1, "mutation never changed the delay"
    s.node_delay[A] = 0
    lows = [s._mutate_delay(0) for _ in range(200)]
    assert min(lows) == 0 and max(lows) <= 2, "lower bound not clamped at 0"
    s.node_delay[A] = 20
    highs = [s._mutate_delay(20) for _ in range(200)]
    assert max(highs) == 20 and min(highs) >= 18, "upper bound not clamped at max"


def test_g5_fork_and_kill_clear_the_spike_ring():
    s = build(max_axonal_delay_ms=5)
    s.spike_ring[30].fill_(1.0)
    s._fork_node(A, 30)
    assert float(s.spike_ring[30].abs().sum()) == 0.0, "fork left in-flight spikes in the child slot"
    s.spike_ring[30].fill_(1.0)
    s.node_delay[30] = 4
    s._kill_node(30)
    assert float(s.spike_ring[30].abs().sum()) == 0.0, "kill left in-flight spikes in the freed slot"
    assert int(s.node_delay[30]) == 0, "kill did not clear the delay"


def test_uniform_init_draws_bounded_heterogeneous_delays():
    s = build(max_axonal_delay_ms=10, axonal_delay_init='uniform')
    con = s.caste == CASTE_CON
    d = s.node_delay[con]
    assert int(d.min()) >= 0 and int(d.max()) <= 10, "initial delays outside [0, max]"
    assert len(set(d.tolist())) >= 3, "uniform init should produce heterogeneous delays"


def _export_text(s):
    import os, tempfile
    path = os.path.join(tempfile.mkdtemp(), "t.pl")
    s.export_telemetry_to_prolog(path, force=True)
    return open(path).read(), path


def test_telemetry_emits_delays_only_when_enabled():
    """Default telemetry is unchanged; with delays enabled every live node reports its own axon delay."""
    plain_txt, _ = _export_text(build())
    assert "axonal_delay(" not in plain_txt, "default telemetry must not change"
    s = build(max_axonal_delay_ms=10, axonal_delay_init='uniform')
    txt, _ = _export_text(s)
    import re
    found = {int(i): int(d) for i, d in re.findall(r"axonal_delay\((\d+), (\d+)\)\.", txt)}
    live = [i for i in range(s.N) if int(s.caste[i]) not in (0, 3)]
    assert sorted(found) == sorted(live), "one axonal_delay fact per live node"
    assert all(found[i] == int(s.node_delay[i]) for i in live), "exported delays must match the substrate"


def test_telemetry_round_trips_through_prolog():
    """The exported delays must be readable and typed by the Prolog ingester (skipped if swipl is absent)."""
    import shutil, subprocess, os, re, tempfile
    swipl = shutil.which("swipl")
    if swipl is None:
        print("(swipl not found: round-trip skipped)")
        return
    s = build(max_axonal_delay_ms=10, axonal_delay_init='uniform')
    with tempfile.TemporaryDirectory() as temp_dir:
        path = str(Path(temp_dir) / "t.pl")
        s.export_telemetry_to_prolog(path, force=True)
        safe_path = Path(path).as_posix().replace("'", "''")
        goal = ("meta_inducer:ingest_telemetry('%s'), "
                "forall(auditor:axonal_delay(I, D), format('~w ~w~n', [I, D])), halt." % safe_path)
        here = Path(__file__).resolve().parent
        module_file = here / "meta_inducer.pl"
        out = subprocess.run([swipl, "-q", "-s", str(module_file), "-g", goal, "-t", "halt"],
                             cwd=str(here), capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, f"SWI-Prolog failed ({out.returncode}): {out.stderr[-1000:]}"
        got = {int(a): int(b) for a, b in re.findall(r'^([0-9]+) ([0-9]+)$', out.stdout, flags=re.M)}
        want = {i: int(s.node_delay[i]) for i in range(s.N) if int(s.caste[i]) not in (0, 3)}
        assert got == want, f"Prolog ingested {len(got)} delays, expected {len(want)}: {out.stderr[-300:]}"


def test_elig_delivered_zero_delay_bit_identical():
    """With all delays zero, delivered == spike_f, so the 'delivered' presynaptic factor must reproduce the
    original 'instant' eligibility and gains exactly."""
    runs = []
    for mode in ("instant", "delivered"):
        s = build(max_axonal_delay_ms=5, elig_presynaptic=mode)
        for step in range(500):
            s.step_oscillators(0.5 * math.sin(2 * math.pi * 54.0 * step * s.dt))
        runs.append(s)
    a, b = runs
    assert int(a.node_delay.abs().sum()) == 0 and int(b.node_delay.abs().sum()) == 0
    assert torch.equal(a.elig, b.elig), "eligibility differs with zero delays"
    assert torch.equal(a.G, b.G), "gains differ with zero delays"


def test_elig_delivered_nonzero_delay_credits_delayed_synapse():
    """A spikes at t=10 with a 5 ms axonal delay, so it arrives at t=15, when T spikes. Only the 'delivered'
    presynaptic factor credits the A->T synapse; 'instant' pairs the spikes 5 ms apart and credits nothing."""
    results = {}
    for mode in ("instant", "delivered"):
        s = build(max_axonal_delay_ms=10, elig_presynaptic=mode)
        s.node_delay[A] = 5
        s.W[T, A] = 0.1
        for t in range(30):
            if t == 10:
                _force_spike(s, A)
            if t == 15:
                _force_spike(s, T)
            s.step_oscillators(0.0)
        results[mode] = (float(s.elig[T, A]), float(s.G[T, A]))
    baseline_g = 1.0 / (1.0 + math.exp(-8.0 * (0.0 - 0.15)))   # sigmoid(-1.2) at elig = 0
    assert results["instant"][0] == 0.0, f"instant rule credited a delayed synapse: {results['instant']}"
    assert results["delivered"][0] > 0.0, "delivered rule did not credit the delayed synapse"
    assert results["delivered"][1] > results["instant"][1], "gain not increased by delayed credit"
    assert abs(results["instant"][1] - baseline_g) < 1e-6, "instant gain moved off baseline"


def test_elig_presynaptic_rejects_unknown_mode():
    try:
        build(elig_presynaptic="multi_tau")
    except AssertionError:
        return
    raise AssertionError("unknown elig_presynaptic accepted")


if __name__ == "__main__":
    import sys, testkit
    sys.exit(testkit.run(testkit.discover(globals())))
