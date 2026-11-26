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

if __name__ == "__main__":
    tests = [test_equilibrium_undefined_without_patterns,
             test_equilibrium_finite_when_patterns_solved,
             test_step1_carrier_predictor_criteria,
             test_input_routing_anchors_isolates_nonanchors,
             test_damped_modes_do_not_self_oscillate,
             test_fork_recomputes_damping_and_respects_octave_cap,
             test_damping_selectivity_across_3hz_comb,
             test_unallocated_and_police_nodes_stay_inert_under_noise]
    failed = 0
    for t in tests:
        try:
            t(); print(f"PASS {t.__name__}")
        except AssertionError as e:
            failed += 1; print(f"FAIL {t.__name__}: {e}")
    print("ALL PASSED" if not failed else f"{failed} FAILED")
