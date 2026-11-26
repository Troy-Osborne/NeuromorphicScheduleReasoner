"""Step 2 characterization tests: two-stage leaky error filter + 10-tick OLS gate.
These record CURRENT behaviour. A change that alters these results must be a deliberate decision."""
from step2 import ols_metrics, cascade, W

def passes_at(k, a=0.35, end=40):
    raw = [1.0 if t >= end - W + 1 + k else 0.0 for t in range(end + 1)]
    V = cascade(raw, a, a)
    b, r, acc = ols_metrics(V[end - W + 1: end + 1])
    return r > 0.80 and acc > 0

def test_alpha035_passes_mid_window():
    assert all(passes_at(k) for k in (3, 4, 5)), "mid-window shifts must pass at alpha=0.35"

def test_alpha035_fails_late_window():
    assert not any(passes_at(k) for k in (7, 8, 9)), "late-window shifts are too short to rise"

def test_no_single_alpha_covers_all_positions():
    for a in (0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.45, 0.60):
        assert not all(passes_at(k, a) for k in range(W)), f"alpha={a} unexpectedly covers all positions"

if __name__ == "__main__":
    import sys, testkit
    sys.exit(testkit.run(testkit.discover(globals())))
