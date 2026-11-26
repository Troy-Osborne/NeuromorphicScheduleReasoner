"""Two candidate onset/confirmation detectors for the per-node prediction-error series.
Standalone: NOT yet wired into symplectic_rf.py (the substrate gate is still the windowed-OLS one).
 ZGate : two-state design -- onset when z > z_on, confirmed after K consecutive onset ticks;
         baseline frozen while flagged.
 Cusum : one-sided Page-Hinkley on the standardized error; baseline frozen while evidence is accumulating."""
import math

class _Base:
    def __init__(self, alpha=0.05, sigma_min=1e-3, warmup=30):
        self.alpha, self.sigma_min, self.warmup, self.t, self.mu, self.var = alpha, sigma_min, warmup, 0, None, 0.0
    def _upd(self, e):
        if self.mu is None: self.mu = e; return
        d = e - self.mu; self.mu += self.alpha * d; self.var = (1 - self.alpha) * (self.var + self.alpha * d * d)
    def _z(self, e): return (e - self.mu) / max(math.sqrt(self.var), self.sigma_min)

class ZGate(_Base):
    def __init__(self, K=4, z_on=2.5, **kw): super().__init__(**kw); self.K, self.z_on, self.run = K, z_on, 0
    def step(self, e):
        self.t += 1
        if self.t <= self.warmup: self._upd(e); return False
        on = self._z(e) > self.z_on
        if on: self.run += 1
        else: self.run = 0; self._upd(e)
        return self.run >= self.K

class Cusum(_Base):
    def __init__(self, h=8.0, k=1.0, **kw): super().__init__(**kw); self.h, self.k, self.S = h, k, 0.0
    def step(self, e):
        self.t += 1
        if self.t <= self.warmup: self._upd(e); return False
        self.S = max(0.0, self.S + self._z(e) - self.k)
        # Freeze the baseline only on strong evidence (S > h/2). Freezing at any evidence (S >= 0.5) lets the
        # baseline learn only from below-average samples: it drifts low and the alarm latches.
        if self.S <= 0.5 * self.h: self._upd(e)
        return self.S > self.h

if __name__ == "__main__":
    import random
    random.seed(0); MU, SD, DELTA = 1.0, 0.2, 0.8            # 4-sigma elevation
    def series(kind, L=0, T=160, start=60):
        out = []
        for t in range(T):
            hi = (kind == "step" and t >= start) or (kind == "blip" and start <= t < start + L)
            out.append(random.gauss(MU + (DELTA if hi else 0.0), SD))
        return out
    def confirmed_after(det, s, start=60, within=14):
        for t, e in enumerate(s):
            if det.step(e) and start <= t < start + within: return t - start + 1
        return None
    cfgs = [("ZGate K=4", lambda: ZGate(K=4)), ("ZGate K=6", lambda: ZGate(K=6)), ("ZGate K=8", lambda: ZGate(K=8)),
            ("Cusum h=6", lambda: Cusum(h=6.0)), ("Cusum h=12", lambda: Cusum(h=12.0))]
    for name, mk in cfgs:
        det = mk(); fa = sum(det.step(random.gauss(MU, SD)) for _ in range(20000)) / 20.0
        delays = [confirmed_after(mk(), series("step")) for _ in range(300)]
        ok = [d for d in delays if d is not None]
        blips = {L: sum(confirmed_after(mk(), series("blip", L)) is not None for _ in range(300)) / 300 for L in (2, 4, 6, 8)}
        print(f"R: {name:10s} false alarms/1000 ticks={fa:5.2f} | step: detected {len(ok)/3:.0f}% mean delay={sum(ok)/max(1,len(ok)):.1f} ticks | blip confirmed % by length " +
              " ".join(f"L{L}={100*v:3.0f}" for L, v in blips.items()))
