import math, torch
import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
def mk(mode):
    torch.manual_seed(0); s = MorphogeneticSubstrate(dict(T.CFG, onset_mode=mode)); s.instantiate_macro_clones(3, 8); return s
def tick(s, f_of, t, amp=0.85, reward=0.5):
    for k in range(100):
        s.step_oscillators(amp*math.sin(2*math.pi*f_of(t)*(t*100+k)*s.dt))
    out = s.step_metabolism_and_rewrites(s._err_accum/max(1, s._err_count), reward_rebate=reward); s._err_accum.zero_(); s._err_count = 0; return out
for mode in ("zgate", "cusum"):
    s = mk(mode); conf_total = 0
    for t in range(60):
        tick(s, lambda t: 45.0, t); conf_total += int(s.onset_confirmed.sum())
    print(f"R: [{mode}] stationary 45 Hz, 60 ticks: confirmations={conf_total}; baseline mu (45Hz node)={float(s.onset_mu[1]):.4f} sd={math.sqrt(float(s.onset_var[1])):.4f}")
for mode in ("ols", "zgate", "cusum"):
    s = mk(mode); con0 = (s.caste == CASTE_CON).clone(); hz = s.omega*1000/(2*math.pi)
    t45 = con0 & ((hz-45).abs() < .5); oth = con0 & ~t45
    first = None; pre = 0; oth_conf = 0; forks = 0; gate_open_ticks = []
    for t in range(50):
        _, gp, nf = tick(s, lambda t: 45.0 if t < 35 else 54.0, t); forks += nf
        if mode != "ols":
            c = s.onset_confirmed
            if t < 35: pre += int(c.sum())
            else:
                oth_conf += int((c & oth).sum())
                if first is None and bool((c & t45).any()): first = t - 35 + 1
        if t >= 35: gate_open_ticks.append(gp)
    con = s.caste == CASTE_CON; freqs = sorted(set(round(float(w)*1000/(2*math.pi)) for w in s.omega[con])); 
    msg = f"first 45Hz-node confirmation {first} ticks after shift; confirmations before shift={pre}; detuned-node confirmations after={oth_conf}; " if mode != "ols" else ""
    print(f"R: [{mode}] shift 45->54 @tick35: {msg}gate_pass per tick after shift={gate_open_ticks}; forks={forks}; CON={int(con.sum())}; carriers={freqs}")
