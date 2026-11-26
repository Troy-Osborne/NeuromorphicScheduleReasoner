"""Regression tests for symplectic_rf.py. Run: python test_substrate_fixes.py
Each test encodes a pass criterion agreed in the Step 1-7 sequence, so later steps
cannot silently break earlier ones."""
import math, os, tempfile
import torch
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON

CFG = dict(max_nodes=256, phasor_dim=4096, seed_nodes=24, resonant_band_hz=(42, 48),
           max_bridge_latency_ms=35, macro_clones=3, initial_energy_budget=19.0,
           verified_test_set='temporal_hold_suite_v1', verification_tolerance=0.05,
           telemetry_mode='lazy_provenance')

def fresh():
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(CFG)
    s.instantiate_macro_clones(3, 8)
    return s

def test_equilibrium_undefined_without_patterns():
    """Step 0 fix: no solved patterns -> eq_ratio is undefined, reported as 'undefined'."""
    s = fresh()
    for step in range(500):
        s.step_oscillators(0.2 * math.sin(2 * math.pi * 45.0 * step * s.dt))
        if (step + 1) % 100 == 0:
            s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
            s._err_accum.zero_(); s._err_count = 0
    assert s.solved_patterns == 0, "warm-up should keep gates closed here"
    assert math.isnan(s.eq_ratio), f"expected undefined, got {s.eq_ratio}"
    path = os.path.join(tempfile.mkdtemp(), "t.pl")
    s.export_telemetry_to_prolog(path, force=True)
    text = open(path).read()
    assert "equilibrium_report(undefined, undefined)." in text, "writer must emit 'undefined'"

def test_equilibrium_finite_when_patterns_solved():
    """Once patterns are solved, the ratio is a finite, non-negative number."""
    s = fresh()
    s.solved_patterns = 1.0
    s.energy_spent_this_dev_tick = 2.0
    le = torch.full((s.N,), 0.1, device=s.device)
    s.step_metabolism_and_rewrites(le, reward_rebate=0.5)
    assert math.isfinite(s.eq_ratio) and s.eq_ratio >= 0, f"bad ratio {s.eq_ratio}"

def test_step1_carrier_predictor_criteria():
    """Step 1 pass criteria, measured on 45 Hz CON nodes across a 45 -> 54 Hz step."""
    s = fresh()
    con = (s.caste == CASTE_CON)
    hz = s.omega * 1000.0 / (2 * math.pi)
    sel = con & ((hz - 45.0).abs() < 0.5)
    assert int(sel.sum()) > 0, "no 45 Hz CON nodes in configuration"
    pre, post = [], []
    for step in range(3600):
        f = 45.0 if step < 3000 else 54.0
        s.step_oscillators(0.2 * math.sin(2 * math.pi * f * step * s.dt))
        e = s.local_error[sel].mean().item()
        if 1000 <= step < 3000: pre.append(e)
        if 3000 <= step < 3600: post.append(e)
        if (step + 1) % 100 == 0:
            s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
            s._err_accum.zero_(); s._err_count = 0
    pm = sum(pre) / len(pre); qm = sum(post) / len(post)
    assert pm < 0.03, f"pre-shift baseline {pm:.4f} not < 0.03"
    assert qm > 3 * pm, f"post-shift {qm:.4f} not > 3x pre {pm:.4f}"

def _plv_and_amp(mode):
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(CFG, input_routing=mode)); s.instantiate_macro_clones(3, 8)
    for step in range(2000):
        s.step_oscillators(0.85 * math.sin(2 * math.pi * 45.0 * step * s.dt))
    con = (s.caste == CASTE_CON); non = con & ~s.sensory_mask
    ap = s.phase_history[s.sensory_mask]
    am = torch.atan2(torch.sin(ap).mean(0), torch.cos(ap).mean(0))
    d = s.phase_history[non] - am
    plv = torch.sqrt(torch.cos(d).mean(1) ** 2 + torch.sin(d).mean(1) ** 2)
    return plv.mean().item(), s.x[non].abs().mean().item(), s.x[s.sensory_mask & con].abs().mean().item()

def test_input_routing_anchors_isolates_nonanchors():
    """Vision: only sensory anchors receive exogenous input. Characterizes both modes."""
    plv_b, amp_nb, amp_ab = _plv_and_amp('broadcast')
    plv_a, amp_na, amp_aa = _plv_and_amp('anchors')
    assert plv_b > 0.80, f"broadcast PLV expected trivially high, got {plv_b:.3f}"
    assert plv_a < plv_b - 0.15, f"anchors PLV {plv_a:.3f} should be clearly below broadcast {plv_b:.3f}"
    assert amp_na < 0.5 * amp_aa, f"non-anchor amplitude {amp_na:.3f} should be < half of anchor {amp_aa:.3f}"

CASTE_UNALLOCATED = 0

def test_damped_modes_do_not_self_oscillate():
    """Legacy (anti-damped) nodes grow from a tiny seed into a limit cycle; damped modes must not."""
    def run(mode):
        torch.manual_seed(0)
        s = MorphogeneticSubstrate(dict(CFG, damping_mode=mode)); s.instantiate_macro_clones(3, 8)
        con = (s.caste == CASTE_CON); s.x[con] = 0.01
        for _ in range(1500): s.step_oscillators(0.0)
        return s.x[con].abs().mean().item()
    assert run('legacy') > 0.1, "legacy nodes should grow from a tiny seed"
    for m in ('bandwidth', 'brf'):
        assert run(m) < 0.01, f"{m}: nodes must decay without input"

def test_fork_recomputes_damping_and_respects_octave_cap():
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(CFG, damping_mode='brf')); s.instantiate_macro_clones(3, 8)
    src = int(torch.where(s.caste == CASTE_CON)[0][0]); tgt = int(torch.where(s.caste == CASTE_UNALLOCATED)[0][0])
    b_src = float(s.b_damp[src]); s._fork_node(src, tgt)
    assert float(s.b_damp[tgt]) < b_src, "brf: a higher-omega child must get a more negative b"
    s.omega[src] = 2 * math.pi * 83.0 / 1000.0
    assert not bool(s._fork_freq_ok()[src]), "forks past one octave above the band floor must be refused"

def _resp(mode):
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(CFG, damping_mode=mode)); s.instantiate_macro_clones(3, 8)
    s.thresh[:] = float('inf'); s.W.zero_()          # isolate the linear resonator response
    con = (s.caste == CASTE_CON); hz = s.omega * 1000.0 / (2 * math.pi); acc = {42: [], 45: [], 48: []}
    for k in range(2500):
        s.step_oscillators(0.2 * math.sin(2 * math.pi * 45.0 * k * s.dt))
        if k >= 1500:
            z = torch.sqrt(s.x ** 2 + s.y ** 2)
            for f in acc: acc[f].append(z[con & ((hz - f).abs() < 0.5)].mean().item())
    m = {f: sum(v) / len(v) for f, v in acc.items()}
    return m[42] / m[45], m[48] / m[45]

def test_damping_selectivity_across_3hz_comb():
    lo, hi = _resp('bandwidth'); assert lo < 0.65 and hi < 0.65, f"bandwidth mode should separate the comb ({lo:.2f},{hi:.2f})"
    lo, hi = _resp('brf');       assert lo > 0.80 and hi > 0.80, f"characterization: BRF margin 15 barely separates it ({lo:.2f},{hi:.2f})"

def test_unallocated_and_police_nodes_stay_inert_under_noise():
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(CFG); s.instantiate_macro_clones(3, 8); g = torch.Generator().manual_seed(5)
    for _ in range(1500): s.step_oscillators(0.6 * torch.randn(1, generator=g).item())
    inert = (s.caste != CASTE_CON)
    assert s.y[inert].abs().max().item() < 1e-6, "non-CON nodes must not integrate external input"

def _dev_ticks(s, t0, n_ticks, amp=0.85, reward=0.5):
    for t in range(n_ticks):
        for k in range(100):
            s.step_oscillators(amp * math.sin(2 * math.pi * 45.0 * (t0 + t * 100 + k) * s.dt))
        s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=reward)
        s._err_accum.zero_(); s._err_count = 0

def test_fork_does_not_blind_other_nodes():
    """A fork resets only the child. Other nodes keep valid per-node metrics; the child stays in warm-up."""
    s = fresh(); _dev_ticks(s, 0, 15)
    con = (s.caste == CASTE_CON)
    src = int(torch.where(con)[0][5]); tgt = int(torch.where(s.alpha <= 0.05)[0][0])
    others = con.clone(); others[src] = False
    s._fork_node(src, tgt)
    for t in range(3):
        _dev_ticks(s, 1500 + t * 100, 1)
        nz = int(((s._last_metrics['r2'] != 0) & others).sum())
        assert nz == int(others.sum()), f"tick {t}: fork zeroed other nodes' metrics ({nz}/{int(others.sum())})"
    assert int(s.node_age[tgt]) < s.node_warmup_ticks, "child must still be in warm-up"

def test_anchors_survive_starvation():
    s = fresh(); s.energy[:] = 0.0; anc = torch.where(s.sensory_mask)[0]
    for _ in range(10): s.step_metabolism_and_rewrites(torch.full((s.N,), 0.5), reward_rebate=0.0)
    assert bool((s.alpha[anc] > 0.99).all()) and bool((s.caste[anc] == CASTE_CON).all()), "anchors must be immune to apoptosis"
    assert int((s.caste == 3).sum()) > 0, "non-anchor nodes should starve to ERA"

def test_smoke_rejects_silent_substrate():
    s = fresh()
    try:
        s.run_smoke_test(steps_ms=300, input_amp=0.0)
    except AssertionError as e:
        assert "silent" in str(e).lower(); return
    raise AssertionError("smoke test passed on a silent substrate")

def _snr_after(mode, drive):
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(CFG, snr_mode=mode)); s.instantiate_macro_clones(3, 8); g = torch.Generator().manual_seed(5)
    for k in range(1500):
        if drive == 'tone': e = 0.85 * math.sin(2 * math.pi * 45.0 * k * s.dt)
        elif drive == 'noise': e = 0.6 * torch.randn(1, generator=g).item()
        else: e = 0.001 * torch.randn(1, generator=g).item()
        s.step_oscillators(e)
    con = (s.caste == CASTE_CON); hz = s.omega * 1000.0 / (2 * math.pi); v = s._snr()
    return v[con & ((hz - 45).abs() < 0.5)].mean().item(), v[con].mean().item()

def test_snr_modes():
    tone45, _ = _snr_after('input', 'tone');   assert 35 < tone45 < 55, f"input SNR on a 45 Hz tone should be ~50, got {tone45:.1f}"
    _, noise = _snr_after('input', 'noise');   assert 0.4 < noise < 2.5, f"input SNR on white noise should be ~1, got {noise:.2f}"
    _, tiny = _snr_after('input', 'tiny');     assert 0.4 < tiny < 2.5, f"input SNR must not depend on drive amplitude, got {tiny:.2f}"
    _, tiny_x = _snr_after('x_analytic', 'tiny'); assert tiny_x > 10, f"characterization: SNR on x cannot see the input ({tiny_x:.1f})"
    tone_l, _ = _snr_after('legacy', 'tone');  assert tone_l >= 99.9, f"characterization: legacy SNR saturates ({tone_l:.1f})"

def test_anchor_layouts():
    torch.manual_seed(0); s = MorphogeneticSubstrate(CFG); s.instantiate_macro_clones(3, 8)
    hz = lambda i: round(float(s.omega[i]) * 1000.0 / (2 * math.pi))
    a = torch.where(s.sensory_mask)[0].tolist()
    assert a == [0, 1, 2] and [hz(i) for i in a] == [42, 45, 48], f"first_n anchors {a}"
    s = MorphogeneticSubstrate(dict(CFG, anchor_layout='per_clone')); s.instantiate_macro_clones(3, 8)
    a = torch.where(s.sensory_mask)[0].tolist()
    assert a == [1, 9, 17] and all(hz(i) == 45 for i in a), f"per_clone anchors {a}"

def test_energy_is_capped():
    s = fresh()
    for _ in range(120): s.step_metabolism_and_rewrites(torch.zeros(s.N), reward_rebate=0.5)
    assert float(s.energy.max()) <= s.energy_cap + 1e-6

def _shift_run(mode, ticks_after=15, **kw):
    """45 Hz for 35 dev ticks then 54 Hz. Returns per-node-class detection facts."""
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(CFG, onset_mode=mode, **kw)); s.instantiate_macro_clones(3, 8)
    hz0 = s.omega * 1000.0 / (2 * math.pi); con0 = (s.caste == CASTE_CON).clone()
    t45 = con0 & ((hz0 - 45).abs() < 0.5); other = con0 & ~t45
    r = dict(before=0, first45=None, other=0, first54=None)
    for t in range(35 + ticks_after):
        f = 45.0 if t < 35 else 54.0
        for k in range(100): s.step_oscillators(0.85 * math.sin(2 * math.pi * f * (t * 100 + k) * s.dt))
        s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
        s._err_accum.zero_(); s._err_count = 0
        c = s.onset_confirmed
        if t < 35: r['before'] += int(c.sum())
        else:
            r['other'] += int((c & other).sum())
            if r['first45'] is None and bool((c & t45).any()): r['first45'] = t - 35 + 1
        hz = s.omega * 1000.0 / (2 * math.pi)
        if t >= 35 and r['first54'] is None and bool(((s.caste == CASTE_CON) & ((hz - 54).abs() < 0.5)).any()): r['first54'] = t - 35 + 1
    r['sub'] = s
    return r

def test_onset_modes_quiet_on_stationary_input():
    for mode in ('zgate', 'cusum'):
        torch.manual_seed(0); s = MorphogeneticSubstrate(dict(CFG, onset_mode=mode)); s.instantiate_macro_clones(3, 8); total = 0
        for t in range(40):
            for k in range(100): s.step_oscillators(0.85 * math.sin(2 * math.pi * 45.0 * (t * 100 + k) * s.dt))
            s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
            s._err_accum.zero_(); s._err_count = 0; total += int(s.onset_confirmed.sum())
        assert total == 0, f"{mode}: {total} confirmations on stationary input"

def test_onset_modes_confirm_shift_only_where_prediction_failed():
    """Only nodes tuned to the old frequency see their prediction fail; detuned nodes see no change."""
    for mode, limit in (('zgate', 8), ('cusum', 8)):
        r = _shift_run(mode)
        assert r['before'] == 0, f"{mode}: confirmations before the shift"
        assert r['first45'] is not None and r['first45'] <= limit, f"{mode}: 45 Hz nodes confirmed after {r['first45']} ticks"
        assert r['other'] == 0, f"{mode}: detuned nodes confirmed ({r['other']})"
        assert r['first54'] is None, f"{mode}: default +3 Hz forks are not expected to reach 54 Hz this fast"   # characterization of the known gap

def test_fork_fan_reaches_new_frequency_within_a_second():
    r = _shift_run('zgate', fork_offsets_hz=(3.0, 6.0, 9.0))
    assert r['first54'] is not None and r['first54'] <= 10, f"fan did not produce a 54 Hz node in time ({r['first54']})"

def test_onset_blip_versus_step_unit():
    def run(mode, series):
        s = MorphogeneticSubstrate(dict(CFG, onset_mode=mode)); s.instantiate_macro_clones(3, 8)
        s.node_age[:] = s.node_warmup_ticks; out = []
        for e in series:
            s._update_onset(torch.full((s.N,), float(e))); out.append(bool(s.onset_confirmed[1]))
        return out
    base = [1.0 + 0.01 * math.sin(i) for i in range(40)]
    step = base + [1.8 + 0.01 * math.sin(i) for i in range(20)]
    for mode, short, long_ in (('zgate', 5, 8), ('cusum', 2, 8)):
        blip_s = base + [1.8] * short + base[:20]; blip_l = base + [1.8] * long_ + base[:20]
        assert not any(run(mode, blip_s)), f"{mode}: a {short}-tick blip must not confirm"
        assert any(run(mode, blip_l)), f"{mode}: an {long_}-tick event should confirm"
        assert any(run(mode, step)), f"{mode}: a sustained step must confirm"

def test_onset_telemetry_is_emitted_and_prolog_safe():
    import tempfile, os
    r = _shift_run('zgate', ticks_after=10); s = r['sub']
    path = os.path.join(tempfile.mkdtemp(), "t.pl"); s.export_telemetry_to_prolog(path, force=True); txt = open(path).read()
    assert "onset_mode(zgate)." in txt and "onset_report(" in txt and "confirmed" in txt
    assert "traj_report(" in txt and "equilibrium_report(" in txt, "existing telemetry terms must be unchanged"

if __name__ == "__main__":
    import sys, testkit
    sys.exit(testkit.run(testkit.discover(globals())))
