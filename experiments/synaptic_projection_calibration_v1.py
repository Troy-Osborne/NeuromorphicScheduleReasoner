"""Evaluate carrier scores on current from an actual synapse in the substrate."""
from __future__ import annotations

import argparse
from functools import partial
import itertools
import math
from pathlib import Path

import torch

from experiments.calibrated_projection_gate_v2 import CARRIERS_HZ
from experiments.experiment_batch import read, write
from experiments.rapid_substrate_checks import make_substrate
from experiments.run_environment import environment_fingerprint, file_sha256
from symplectic_rf import MorphogeneticSubstrate, carrier_projection_ratio

ROOT = Path(__file__).resolve().parents[1]
STIMULI = ("target", "adjacent_low", "adjacent_high", "matched_rate_random", "silent")
WINDOWS = (100, 333)


def event_times(seed, carrier, window_ms, stimulus):
    generator = torch.Generator().manual_seed(seed)
    phase = float(torch.rand((), generator=generator))
    frequency = carrier + {"adjacent_low": -3., "adjacent_high": 3.}.get(stimulus, 0.)
    period = 1000. / frequency
    times = {round((i + phase) * period) for i in range(math.ceil(window_ms / period))}
    times = {time for time in times if time < window_ms}
    if stimulus == "silent":
        return set()
    if stimulus == "matched_rate_random":
        return set(torch.randperm(window_ms, generator=generator)[:len(times)].tolist())
    return times


def measure(seed, carrier, window_ms, stimulus):
    s = make_substrate(seed)
    s._init_con_node(1, carrier)
    s.W.zero_()
    s.G.zero_()
    s.W[1, 0] = (.8, 1.5, 2.2)[seed % 3]
    s.G[1, 0] = .5
    events = event_times(seed, carrier, window_ms, stimulus)
    current = []
    for tick in range(window_ms):
        # A controlled presynaptic spike source makes the carrier definition
        # independent of the downstream response and its adaptive gain.
        s.x[0] = 0.
        s.y[0] = float(s.thresh[0]) if tick in events else 0.
        s.step_oscillators(0.)
        current.append(float(s.I_history[1, -1]))
    angles = torch.tensor([carrier, carrier - 3, carrier + 3]) * (math.tau / 1000)
    scores = carrier_projection_ratio(torch.tensor(current).expand(3, -1), angles, s.dt).tolist()
    if window_ms == s.SNR_win and not math.isclose(scores[0], float(s._snr()[1]), abs_tol=1e-6):
        raise ValueError("Downstream input-current score disagrees with the live engine")
    return {"seed": seed, "carrier_hz": carrier, "stimulus": stimulus, "event_count": len(events),
            "expected_on_band": stimulus == "target", "target_projection": scores[0],
            "local_contrast": scores[0] - max(scores[1:]), "downstream_current": current}


def score(development, evaluation, metric):
    largest_negative = max(row[metric] for row in development if not row["expected_on_band"])
    smallest_positive = min(row[metric] for row in development if row["expected_on_band"])
    threshold = (largest_negative + smallest_positive) / 2
    strata = {stimulus: {"trials": 0, "accepted": 0} for stimulus in STIMULI}
    for row in evaluation:
        record = strata[row["stimulus"]]
        record["trials"] += 1
        record["accepted"] += int(row[metric] > threshold)
    return {"largest_development_negative": largest_negative, "smallest_development_positive": smallest_positive,
            "separated_in_development": largest_negative < smallest_positive, "candidate_threshold": threshold,
            "evaluation": strata}



class RoleCalibratedSubstrate(MorphogeneticSubstrate):
    """Experimental margin above each input role's predeclared threshold."""

    def __init__(self, config, *, anchor_threshold, synaptic_threshold):
        super().__init__(config, device="cpu")
        self.anchor_threshold = anchor_threshold
        self.synaptic_threshold = synaptic_threshold

    def _snr(self):
        offset = 3. * math.tau / 1000.
        # Merge all carriers into a single projection call. The original
        # history is shared: neighbors are fitted to the same current trace.
        history = self.I_history.repeat(3, 1)
        omega = torch.cat((self.omega, self.omega - offset, self.omega + offset))
        center, lower, upper = carrier_projection_ratio(history, omega, self.dt).split(self.N)
        return torch.where(self.sensory_mask, center - self.anchor_threshold,
                           center - torch.maximum(lower, upper) - self.synaptic_threshold)


def developmental_pilot(artifact, anchor_artifact):
    from experiments.fork_gate_diagnostic import run_condition

    historical = read(anchor_artifact)
    if (historical.get("schema") != "nsr.calibrated_projection_gate/2"
            or historical.get("passes_declared_context") is not True
            or historical.get("window_ms") != 100
            or historical.get("source_sha256", {}).get("symplectic_rf.py") != file_sha256(ROOT / "symplectic_rf.py")):
        raise ValueError("A verified 100 ms anchor calibration for this substrate is required")
    anchor = historical["calibration"]["threshold"]
    if type(anchor) not in (int, float) or not math.isfinite(anchor) or anchor <= 0:
        raise ValueError("Invalid anchor threshold")
    metrics = artifact["windows"][0]["metrics"]["local_contrast"]
    passed = all(row["accepted"] == (row["trials"] if label == "target" else 0)
                 for label, row in metrics["evaluation"].items())
    if not metrics["separated_in_development"] or not passed:
        raise ValueError("Downstream calibration must pass before the developmental pilot")
    synaptic = metrics["candidate_threshold"]
    factory = partial(RoleCalibratedSubstrate, anchor_threshold=anchor, synaptic_threshold=synaptic)
    arms = []
    for seed, role_gate in itertools.product((7, 11), (False, True)):
        options = {"substrate_factory": factory} if role_gate else {}
        threshold = 0. if role_gate else anchor
        summary, _ = run_condition("anchors_projection_input_fan", seed, 35, 40, .5, 1,
                                   snr_threshold=threshold, **options)
        arms.append({"seed": seed, "score": "role_specific_margin" if role_gate else "single_projection_ratio",
                     "forks": summary["total_forks_created"], "gate_passes": summary["total_gate_pass_node_ticks"],
                     "first_failed_gate_counts": summary["first_failed_gate_counts"]})
    return {"scope": "anchor-only drive, phase-continuous shift, adaptive gain and fixed development schedule",
            "anchor_calibration_sha256": file_sha256(anchor_artifact), "anchor_threshold": anchor,
            "synaptic_contrast_threshold": synaptic, "arms": arms,
            "fork_diagnostic_sha256": file_sha256(ROOT / "experiments/fork_gate_diagnostic.py")}

def experiment():
    torch.set_num_threads(1)
    windows = []
    for window in WINDOWS:
        development = [measure(seed, carrier, window, stimulus) for seed, carrier, stimulus
                       in itertools.product(range(8), CARRIERS_HZ, STIMULI)]
        evaluation = [measure(seed, carrier, window, stimulus) for seed, carrier, stimulus
                      in itertools.product(range(100, 108), CARRIERS_HZ, STIMULI)]
        windows.append({"window_ms": window, "development": development, "evaluation": evaluation,
                        "metrics": {key: score(development, evaluation, key)
                                    for key in ("target_projection", "local_contrast")}})
    sources = ("experiments/synaptic_projection_calibration_v1.py", "experiments/calibrated_projection_gate_v2.py",
               "experiments/rapid_substrate_checks.py", "symplectic_rf.py")
    return {"schema": "nsr.synaptic_projection_calibration/1",
            "scope": "one excitatory synapse with adaptive gain, forced presynaptic spike times",
            "source_sha256": {name: file_sha256(ROOT / name) for name in sources},
            "environment": environment_fingerprint(), "windows": windows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--anchor-calibration", type=Path,
                        help="use a passing anchor calibration to run an additional developmental pilot")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a fresh output path")
    result = experiment()
    if args.anchor_calibration:
        try:
            result["developmental_pilot"] = developmental_pilot(result, args.anchor_calibration)
        except (KeyError, OSError, ValueError) as exc:
            parser.error(str(exc))
    write(args.output, result)
    for window in result["windows"]:
        print(window["window_ms"], window["metrics"])


if __name__ == "__main__":
    main()
