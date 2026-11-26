"""Characterization tests for the standalone onset detectors (see onset_detectors.py)."""
import random
from onset_detectors import ZGate, Cusum

MU, SD, DELTA = 1.0, 0.2, 0.8        # 4-sigma elevation


def _series(kind, L=0, T=160, start=60):
    out = []
    for t in range(T):
        hi = (kind == "step" and t >= start) or (kind == "blip" and start <= t < start + L)
        out.append(random.gauss(MU + (DELTA if hi else 0.0), SD))
    return out


def _confirmed(det, s, start=60, within=14):
    return any(det.step(e) and start <= t < start + within for t, e in enumerate(s))


def _rate(mk, kind, L=0, n=300):
    return sum(_confirmed(mk(), _series(kind, L)) for _ in range(n)) / n


def test_no_false_alarms_on_stationary_noise():
    random.seed(1)
    for mk in (lambda: ZGate(K=6), lambda: Cusum(h=12.0)):
        det = mk(); fa = sum(det.step(random.gauss(MU, SD)) for _ in range(20000))
        assert fa == 0, f"{fa} false alarms in 20000 stationary ticks"


def test_sustained_step_is_detected():
    random.seed(2)
    assert _rate(lambda: ZGate(K=6), "step") > 0.75
    assert _rate(lambda: Cusum(h=12.0), "step") > 0.90


def test_short_blips_are_rejected_longer_ones_are_not():
    """No detector can tell a blip from a step before its detection delay: K / h encode the longest blip to reject."""
    random.seed(3)
    assert _rate(lambda: ZGate(K=6), "blip", 4) < 0.05 and _rate(lambda: ZGate(K=6), "blip", 8) > 0.5
    assert _rate(lambda: Cusum(h=12.0), "blip", 2) < 0.05 and _rate(lambda: Cusum(h=12.0), "blip", 8) > 0.5


def test_cusum_baseline_does_not_latch():
    """Regression: freezing the baseline at any evidence made it learn only low samples and the alarm latched."""
    random.seed(4); det = Cusum(h=6.0)
    alarms = sum(det.step(random.gauss(MU, SD)) for _ in range(5000))
    assert alarms == 0


if __name__ == "__main__":
    import sys, testkit
    sys.exit(testkit.run(testkit.discover(globals())))
