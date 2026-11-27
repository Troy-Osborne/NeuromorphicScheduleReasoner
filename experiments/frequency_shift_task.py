"""Controlled frequency-shift task for comparing substrate fork strategies.

Run from the repository root:
    python experiments/frequency_shift_task.py --output results/frequency_shift.jsonl

Each JSONL row is one (strategy, seed) run, including the complete run configuration,
measured probe outcomes, and fork count. The task readout is a small, explicit
frequency classifier over oscillator amplitudes; it does not inspect onset flags or
award credit for creating nodes.
"""
import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

import torch

# Support both `python experiments/frequency_shift_task.py` and module imports.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from experiments.trial_state import independent_probe
from symplectic_rf import CASTE_CON, MorphogeneticSubstrate

PRE_TICKS = 35
POST_TICKS = 110
PROBE_MS = 1000
PROBE_WINDOW_MS = 500
DRIVE_AMPLITUDE = 0.85
REWARD_REBATE = 0.5

# The stationary condition is a negative control for unsolicited adaptation;
# no_fork_shift is the task baseline. All conditions share the same initialization.
CONDITIONS = (
    {"name": "no_fork_shift", "shift": True, "offsets_hz": (3.0,), "max_forks": 0},
    {"name": "single_plus3_shift", "shift": True, "offsets_hz": (3.0,), "max_forks": 4},
    {"name": "fan_3_6_9_shift", "shift": True, "offsets_hz": (3.0, 6.0, 9.0), "max_forks": 4},
    {"name": "no_fork_stationary", "shift": False, "offsets_hz": (3.0,), "max_forks": 0},
)


def decode_frequency(amplitudes, carrier_hz, alpha, caste, targets=(45.0, 54.0)):
    """Return predicted class and measured class scores from oscillator responses.

    Each live CON oscillator contributes its measured RMS state amplitude to the
    nearest task-frequency pool. Pool scores are alpha-weighted means, so extra
    clones do not automatically win merely by increasing the pool size.
    """
    if len(targets) != 2 or targets[0] == targets[1]:
        raise ValueError("expected two distinct target frequencies")
    scores = {}
    active = (caste == CASTE_CON) & (alpha > 0.1)
    half_width = abs(targets[1] - targets[0]) / 2.0
    distances = [(carrier_hz - target).abs() for target in targets]
    # An equidistant carrier belongs to neither pool. Use a small tolerance
    # in Hz for rounding from the float32 rad/ms representation.
    ambiguous = torch.isclose(distances[0], distances[1], atol=1e-5, rtol=0.)
    for i, target in enumerate(targets):
        pool = active & ~ambiguous & (distances[i] <= half_width) & (distances[i] < distances[1-i])
        if bool(pool.any()):
            weights = alpha[pool]
            scores[str(int(target))] = float((amplitudes[pool] * weights).sum() / weights.sum())
        else:
            scores[str(int(target))] = 0.0
    # Do not award the lower-frequency class by default on silence or ties.
    a, b = (scores[str(int(target))] for target in targets)
    if not all(math.isfinite(v) for v in (a,b)) or max(a,b) <= 0 or math.isclose(a,b,rel_tol=1e-6,abs_tol=1e-8):
        return None, scores
    return int(targets[0] if a > b else targets[1]), scores


def measure_probe(substrate, target_hz, probe_ms=PROBE_MS, amplitude=DRIVE_AMPLITUDE,
                  phase_offset=0.0):
    """Measure one labeled sine probe using the live oscillator-state readout."""
    substrate = independent_probe(substrate)
    keep = min(PROBE_WINDOW_MS, probe_ms)
    sum_sq = torch.zeros(substrate.N, dtype=torch.float32, device=substrate.device)
    kept = 0
    for step in range(probe_ms):
        time_s = step * substrate.dt
        drive = amplitude * math.sin(2.0 * math.pi * target_hz * time_s + phase_offset)
        substrate.step_oscillators(drive)
        if step >= probe_ms - keep:
            sum_sq += substrate.x.square() + substrate.y.square()
            kept += 1
    rms = torch.sqrt(sum_sq / max(kept, 1))
    carriers = substrate.omega * 1000.0 / (2.0 * math.pi)
    prediction, scores = decode_frequency(rms, carriers, substrate.alpha, substrate.caste)
    return {"target_hz": float(target_hz), "phase_offset_rad": float(phase_offset),
            "prediction_hz": prediction, "abstained": prediction is None,
            "correct": prediction == int(target_hz), "pool_rms": scores}


def run_condition(condition, seed, pre_ticks=PRE_TICKS, post_ticks=POST_TICKS,
                  probe_ms=PROBE_MS):
    """Adapt to the configured stream, then score balanced 45/54 Hz probe trials."""
    torch.manual_seed(seed)
    cfg = dict(T.CFG, onset_mode="zgate", snr_mode="input",
               fork_offsets_hz=condition["offsets_hz"],
               max_forks_per_tick=condition["max_forks"])
    substrate = MorphogeneticSubstrate(cfg)
    substrate.instantiate_macro_clones(3, 8)
    forks = 0
    # Preserve phase through the frequency shift. V2 used global time * new
    # frequency, introducing a separate phase discontinuity at the shift.
    phase = 0.0
    for tick in range(pre_ticks + post_ticks):
        if tick < pre_ticks:
            frequency = 45.0
        else:
            frequency = 54.0 if condition["shift"] else 45.0
        for k in range(100):
            drive = DRIVE_AMPLITUDE * math.sin(phase)
            phase = (phase + 2.0 * math.pi * frequency * substrate.dt) % (2.0 * math.pi)
            substrate.step_oscillators(drive)
        _, _, tick_forks = substrate.step_metabolism_and_rewrites(
            substrate._err_accum / max(1, substrate._err_count),
            reward_rebate=REWARD_REBATE)
        substrate._err_accum.zero_()
        substrate._err_count = 0
        forks += tick_forks

    probes = []
    # Balanced, deterministic probes; opposing phases limit phase-specific luck.
    for target in (45.0, 54.0):
        for phase in (0.0, math.pi / 2.0):
            probes.append(measure_probe(substrate, target, probe_ms, phase_offset=phase))
    accuracy = sum(int(p["correct"]) for p in probes) / len(probes)
    per_class = {
        str(target): sum(int(p["correct"]) for p in probes if p["target_hz"] == target)
        / sum(1 for p in probes if p["target_hz"] == target)
        for target in (45.0, 54.0)
    }
    return {
        "schema_version": 3,
        "protocol": "frequency_shift_independent_probes_phase_continuous_v3",
        "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (Path(__file__).resolve(), ROOT/"symplectic_rf.py",
                                    ROOT/"experiments/trial_state.py", ROOT/"test_substrate_fixes.py")},
        "condition": condition["name"],
        "seed": int(seed),
        "config": {
            "pre_ticks": int(pre_ticks), "post_ticks": int(post_ticks),
            "probe_ms": int(probe_ms), "probe_window_ms": min(PROBE_WINDOW_MS, probe_ms),
            "drive_amplitude": DRIVE_AMPLITUDE, "reward_rebate": REWARD_REBATE,
            "pre_shift_hz": 45.0,
            "post_shift_hz": 54.0 if condition["shift"] else 45.0,
            "onset_mode": "zgate", "snr_mode": "input",
            "fork_offsets_hz": list(condition["offsets_hz"]),
            "max_forks_per_tick": int(condition["max_forks"]),
            "probe_targets_hz": [45.0, 54.0], "probe_phases_rad": [0.0, math.pi / 2.0],
            "shift_phase_policy": "continuous", "tie_policy": "abstain_count_as_wrong",
            "max_nodes": int(T.CFG["max_nodes"]), "seed_nodes": int(T.CFG["seed_nodes"]),
            "torch_version": torch.__version__, "python_version": platform.python_version(),
        },
        "outcome": {
            "task_reward": accuracy,
            "balanced_accuracy": accuracy,
            "abstentions": sum(p["abstained"] for p in probes),
            "accuracy_by_target_hz": per_class,
            "forks_created": int(forks),
            "final_live_con_nodes": int(((substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)).sum()),
            "probes": probes,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("frequency_shift_results_v3.jsonl"),
                        help="JSONL output path (one record per condition and seed)")
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(10)))
    parser.add_argument("--pre-ticks", type=int, default=PRE_TICKS)
    parser.add_argument("--post-ticks", type=int, default=POST_TICKS)
    parser.add_argument("--probe-ms", type=int, default=PROBE_MS)
    args = parser.parse_args(argv)
    if args.pre_ticks < 1 or args.post_ticks < 1 or args.probe_ms < 1:
        parser.error("tick counts and probe duration must be positive")
    if len(set(args.seeds)) != len(args.seeds):
        parser.error("seeds must be unique")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as out:
        for condition in CONDITIONS:
            rewards = []
            for seed in args.seeds:
                record = run_condition(condition, seed, args.pre_ticks, args.post_ticks, args.probe_ms)
                out.write(json.dumps(record, sort_keys=True) + "\n")
                out.flush()
                reward = record["outcome"]["task_reward"]
                rewards.append(reward)
                print(f"{condition['name']:24s} seed={seed:3d} task_reward={reward:.3f} "
                      f"forks={record['outcome']['forks_created']}")
            print(f"  mean measured task reward: {sum(rewards) / max(1, len(rewards)):.3f}")
    print(f"Wrote reproducible run records to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
