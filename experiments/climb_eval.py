import math, torch, io, contextlib
import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
def run(label, n_after=100, **kw):
    torch.manual_seed(0)
    s = MorphogeneticSubstrate(dict(T.CFG, onset_mode='zgate', **kw))
    with contextlib.redirect_stdout(io.StringIO()):
        s.instantiate_macro_clones(3, 8)
        first54 = None; forks = 0
        for t in range(35 + n_after):
            f = 45.0 if t < 35 else 54.0
            for k in range(100): s.step_oscillators(0.85*math.sin(2*math.pi*f*(t*100+k)*s.dt))
            _, _, nf = s.step_metabolism_and_rewrites(s._err_accum/max(1, s._err_count), reward_rebate=0.5); s._err_accum.zero_(); s._err_count = 0; forks += nf
            hz = s.omega*1000/(2*math.pi); con = s.caste == CASTE_CON
            if first54 is None and bool((con & ((hz-54).abs() < .5)).any()): first54 = t - 35 + 1
    con = s.caste == CASTE_CON; hz = s.omega*1000/(2*math.pi)
    cnt = {int(round(float(f))): int((con & ((hz-f).abs() < .5)).sum()) for f in (42, 45, 48, 51, 54, 57)}
    print(f"R: {label:44s} forks={forks:3d} first 54 Hz node {first54} ticks after shift; carrier counts={cnt}")
run("default (+3 Hz, no inheritance)")
run("+3 Hz with inherited baseline (hill-climb)", n_after=110, onset_inherit_baseline=True)
run("fan (+3,+6,+9), no inheritance", fork_offsets_hz=(3.0, 6.0, 9.0))
run("fan (+3,+6,+9) with inherited baseline", fork_offsets_hz=(3.0, 6.0, 9.0), onset_inherit_baseline=True)
