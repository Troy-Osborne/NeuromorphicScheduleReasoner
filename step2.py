import math
W = 10  # dev-tick window used by the gate

def ols_metrics(vals):
    T = len(vals); t = list(range(T)); tm = sum(t)/T; em = sum(vals)/T
    tv = sum((ti-tm)**2 for ti in t)
    b1 = sum((ti-tm)*(v-em) for ti, v in zip(t, vals))/tv
    pred = [em + b1*(ti-tm) for ti in t]
    ss_res = sum((v-p)**2 for v, p in zip(vals, pred)); ss_tot = sum((v-em)**2 for v in vals)
    r2 = 1 - ss_res/max(ss_tot, 1e-12)
    h = T//2
    def seg(a, b):
        tt = t[a:b]; ss = vals[a:b]; tmm = sum(tt)/len(tt); smm = sum(ss)/len(ss)
        return sum((x-tmm)*(y-smm) for x, y in zip(tt, ss))/sum((x-tmm)**2 for x in tt)
    accel = seg(h, T) - seg(0, h)
    return b1, r2, accel

def cascade(e_raw_seq, a1=0.35, a2=0.35):
    u = V = 0.0; out = []
    for e in e_raw_seq:
        u = (1-a1)*u + a1*e
        V = (1-a2)*V + a2*u
        out.append(V)
    return out

# Synthetic step: raw error 0 before a shift, a sustained level after it (what Step 1 produces)
def window_after_step(level=1.0, pre_ticks=3):
    raw = [0.0]*pre_ticks + [level]*(W + 4)
    V = cascade(raw)
    return V[pre_ticks: pre_ticks + W]

vals = window_after_step()
print("V over window:", [round(v,3) for v in vals])
b1, r2, acc = ols_metrics(vals)
print(f"step input : beta1={b1:+.4f}  r2={r2:.3f}  accel={acc:+.4f}  -> pass R2>0.80 & accel>0: {r2>0.80 and acc>0}")

# Negative control: a single-tick pulse (what a fast predictor would give)
pulse = [0.0]*3 + [1.0] + [0.0]*(W+3)
Vp = cascade(pulse)[3:3+W]
b1p, r2p, accp = ols_metrics(Vp)
print(f"pulse input: beta1={b1p:+.4f}  r2={r2p:.3f}  accel={accp:+.4f}  -> should NOT pass: {not (r2p>0.80 and accp>0)}")

# Sensitivity to the sustained level and the shift position inside the window
for pre in [1, 2, 3, 4]:
    for lvl in [0.1, 1.0]:
        v = window_after_step(level=lvl, pre_ticks=pre)
        b, r, a = ols_metrics(v)
        print(f"pre={pre} level={lvl}: r2={r:.3f} accel={a:+.4f} beta1={b:+.4f}")
