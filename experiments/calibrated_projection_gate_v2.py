"""Calibrate an input-current carrier gate from measured substrate histories."""
from __future__ import annotations

import argparse
import itertools
import math
from pathlib import Path

import torch

from experiments.experiment_batch import write
from experiments.rapid_substrate_checks import make_substrate
from experiments.run_environment import environment_fingerprint, file_sha256
from symplectic_rf import carrier_projection_ratio

ROOT = Path(__file__).resolve().parents[1]
CARRIERS_HZ = (45., 54., 57., 60., 63.)
PREDECLARED_STIMULI = (
    "silence", "white_noise", "colored_noise", "target_tone", "target_plus_noise_10db",
    "adjacent_low", "adjacent_high", "off_band",
)
TARGETS = {"target_tone", "target_plus_noise_10db"}
WINDOW = 100


def waveform(seed, carrier, stimulus):
    generator = torch.Generator().manual_seed(seed + 321)
    times = torch.arange(WINDOW, dtype=torch.float64) / 1000
    phase = float(torch.rand((), generator=generator)) * math.tau
    amplitude = (.05, .15, .35)[seed % 3]
    white = torch.randn(WINDOW, generator=generator, dtype=times.dtype)
    if stimulus == "silence":
        return torch.zeros_like(times), None
    if stimulus == "white_noise":
        return amplitude * white, None
    if stimulus == "colored_noise":
        colored = white.clone()
        for i in range(1, WINDOW):
            colored[i] = .9 * colored[i - 1] + white[i]
        return amplitude * colored / colored.square().mean().sqrt(), None
    freq = {
        "target_tone": carrier, "target_plus_noise_10db": carrier,
        "adjacent_low": carrier - 3, "adjacent_high": carrier + 3, "off_band": 85.,
    }[stimulus]
    tone = amplitude * torch.sin(math.tau * freq * times + phase)
    if stimulus == "target_plus_noise_10db":
        noise = white * (tone.square().mean() / (10 * white.square().mean())).sqrt()
        realised = float(10 * torch.log10(tone.square().mean() / noise.square().mean()))
        return tone + noise, realised
    return tone, None


def measure(seed, carrier, stimulus):
    s = make_substrate(seed)
    s._init_con_node(0, carrier)
    drive, realised = waveform(seed, carrier, stimulus)
    for sample in drive.tolist():
        s.step_oscillators(sample)
    current = s.I_history[0:1]
    state = s.x_history[0:1]
    omega = s.omega[0:1]
    projection = float(carrier_projection_ratio(current, omega, s.dt)[0])
    if not math.isclose(projection, float(s._snr()[0]), abs_tol=1e-5):
        raise ValueError("Numerical projection disagrees with the live engine gate")
    return {"seed": seed, "carrier_hz": carrier, "stimulus": stimulus, "realised_stimulus_snr_db": realised,
            "input_current_projection_ratio": projection,
            "state_projection_ratio": float(carrier_projection_ratio(state, omega, s.dt)[0]),
            "expects_on_band": stimulus in TARGETS}


def calibrate(rows):
    positives = [r["input_current_projection_ratio"] for r in rows if r["expects_on_band"]]
    negatives = [r["input_current_projection_ratio"] for r in rows if not r["expects_on_band"]]
    if not positives or not negatives:
        raise ValueError("Calibration requires both on-band and off-band examples")
    low, high = max(negatives), min(positives)
    return {"largest_development_negative": low, "smallest_development_positive": high,
            "threshold": (low + high) / 2 if low < high else None}


def growth_pilot(threshold):
    from experiments.fork_gate_diagnostic import run_condition

    arms = []
    for name, value in (("fitted_anchor_threshold", threshold), ("historical_numeric_threshold", 3.)):
        summary, _ = run_condition("broadcast_projection_input_fan", seed=7, pre_ticks=35, post_ticks=40,
                                   reward_rebate=.5, torch_threads=1, snr_threshold=value)
        arms.append({"arm": name, "threshold": value, "offspring": summary["total_forks_created"],
                     "parent_events": summary["parent_events"], "gate_passes": summary["total_gate_pass_node_ticks"],
                     "first_failed_gate_counts": summary["first_failed_gate_counts"]})
    return {"scope": "single-seed projection-input diagnostic following development calibration",
            "seed": 7, "pre_ticks": 35, "post_ticks": 40, "arms": arms}


def experiment(run_growth=False):
    torch.set_num_threads(1)
    development = [measure(*factors) for factors in itertools.product(range(12), CARRIERS_HZ, PREDECLARED_STIMULI)]
    evaluation = [measure(*factors) for factors in itertools.product(range(100, 112), CARRIERS_HZ, PREDECLARED_STIMULI)]
    threshold = calibrate(development)
    gate = threshold["threshold"]
    counts = {}
    for row in evaluation:
        row["accepted"] = row["input_current_projection_ratio"] > gate if gate is not None else None
        test = counts.setdefault(row["stimulus"], {"trials": 0, "accepted": 0, "correct": 0})
        test["trials"] += 1
        test["accepted"] += int(row["accepted"] is True)
        test["correct"] += int(row["accepted"] is row["expects_on_band"])
    certified_context = gate is not None and all(test["correct"] == test["trials"] for test in counts.values())
    sources = ("experiments/calibrated_projection_gate_v2.py", "experiments/rapid_substrate_checks.py",
               "experiments/fork_gate_diagnostic.py", "test_substrate_fixes.py", "symplectic_rf.py")
    return {"schema": "nsr.calibrated_projection_gate/2", "environment": environment_fingerprint(),
            "source_sha256": {name: file_sha256(ROOT / name) for name in sources}, "window_ms": WINDOW,
            "calibration": threshold, "evaluation_counts": counts,
            "passes_declared_context": certified_context,
            "scope": "explicitly driven sensory input current, 100 ms and declared stimuli",
            "development": development, "evaluation": evaluation,
            "growth_pilot": growth_pilot(gate) if run_growth and certified_context else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--growth-pilot", action="store_true",
                        help="run the small matched growth diagnostic if the declared gate context passes")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh output path")
    result = experiment(args.growth_pilot)
    write(args.output, result)
    print(result["calibration"], result["evaluation_counts"], result["passes_declared_context"])


if __name__ == "__main__":
    main()
