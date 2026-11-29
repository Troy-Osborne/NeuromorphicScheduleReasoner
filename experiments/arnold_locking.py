"""Empirical diagnostic for possible frequency locking in MorphogeneticSubstrate.

Run from the repository root:
    python experiments/arnold_locking.py

This experiment compares paired oscillators with reciprocal coupling against an
uncoupled control. It reports phase-locking values for selected carrier pairs;
it deliberately does not assert that locking must occur. A positive result is
specific to this configuration and is not, by itself, evidence of rendezvous or
composition on a task.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from symplectic_rf import MorphogeneticSubstrate
from experiments.run_environment import environment_fingerprint, file_sha256

CASES = (
    (45.0, 45.0, 1, 1),
    (45.0, 90.0, 1, 2),
    (45.0, 46.0, 1, 1),
    (45.0, 50.0, 9, 10),
    (45.0, 60.0, 3, 4),
)


def _make_substrate(seed: int, coupling: float) -> MorphogeneticSubstrate:
    """Create a minimal two-CON substrate with optional reciprocal coupling."""
    torch.manual_seed(seed)
    config = {
        "max_nodes": 3,
        "phasor_dim": 32,
        "seed_nodes": 2,
        "resonant_band_hz": (42, 48),
        "initial_energy_budget": 2.0,
        "telemetry_mode": "lazy_provenance",
        "damping_mode": "legacy",
        "input_routing": "broadcast",
    }
    substrate = MorphogeneticSubstrate(config)
    substrate.instantiate_macro_clones(1, 3)

    # Keep only the two CON oscillators active and remove random initial edges.
    substrate.alpha[2] = 0.0
    substrate.W.zero_()
    substrate.G.zero_()
    substrate.elig.zero_()
    substrate.W[0, 1] = float(coupling)
    substrate.W[1, 0] = float(coupling)
    # The substrate updates G from eligibility during stepping. Start with a
    # nonzero gain so this is a real coupled condition from the first tick.
    substrate.G[0, 1] = 1.0
    substrate.G[1, 0] = 1.0
    # Start with a reproducible relative phase and a small seed; legacy damping
    # supplies the substrate's self-oscillatory dynamics without external drive.
    substrate.x[0] = 0.01
    substrate.y[0] = 0.0
    substrate.x[1] = 0.0
    substrate.y[1] = 0.01
    return substrate


def _set_carrier(substrate: MorphogeneticSubstrate, node: int, frequency_hz: float) -> None:
    substrate.omega[node] = 2.0 * math.pi * float(frequency_hz) / 1000.0
    substrate.b_damp[node] = substrate._damping_rate(substrate.omega[node])


def _phase_locking_value(phases_a: list[float], phases_b: list[float], p: int, q: int) -> float | None:
    """PLV of q*phase_A - p*phase_B; p:q is the tested f_A:f_B ratio."""
    if len(phases_a) != len(phases_b):
        raise ValueError("Phase sample counts must match")
    if len(phases_a) < 2:
        return None
    a = torch.tensor(phases_a, dtype=torch.float64)
    b = torch.tensor(phases_b, dtype=torch.float64)
    relative = q * a - p * b
    return float(torch.abs(torch.exp(1j * relative).mean()).item())


def measure_case(
    frequency_a: float,
    frequency_b: float,
    p: int,
    q: int,
    *,
    coupling: float,
    seed: int,
    duration_ms: int,
    warmup_ms: int,
    fixed_gain: bool = False,
) -> dict:
    """Measure phase locking in the final interval of an unforced oscillator pair."""
    substrate = _make_substrate(seed, coupling)
    _set_carrier(substrate, 0, frequency_a)
    _set_carrier(substrate, 1, frequency_b)
    phase_a: list[float] = []
    phase_b: list[float] = []
    spike_a = 0
    spike_b = 0
    effective = []

    for step in range(duration_ms):
        if fixed_gain:
            substrate.G[0, 1] = substrate.G[1, 0] = 1.0
        if step >= warmup_ms:
            effective.append([float(substrate.W[0, 1] * substrate.G[0, 1]),
                              float(substrate.W[1, 0] * substrate.G[1, 0])])
        spikes = substrate.step_oscillators(0.0)
        if step >= warmup_ms:
            amp_a = math.hypot(float(substrate.x[0]), float(substrate.y[0]))
            amp_b = math.hypot(float(substrate.x[1]), float(substrate.y[1]))
            # Ignore near-zero state where atan2 phase is numerically uninformative.
            if amp_a > 0.05 and amp_b > 0.05:
                phase_a.append(math.atan2(float(substrate.y[0]), float(substrate.x[0])))
                phase_b.append(math.atan2(float(substrate.y[1]), float(substrate.x[1])))
            spike_a += int(bool(spikes[0]))
            spike_b += int(bool(spikes[1]))

    return {
        "frequency_a_hz": frequency_a,
        "frequency_b_hz": frequency_b,
        "ratio_p": p,
        "ratio_q": q,
        "coupling": coupling,
        "plv": _phase_locking_value(phase_a, phase_b, p, q),
        "phase_window_samples": len(effective),
        "phase_amplitude_floor": 0.05,
        "effective_coupling": {
            "min_by_edge": [min(edge) for edge in zip(*effective)],
            "max_by_edge": [max(edge) for edge in zip(*effective)],
        },
        "valid_phase_samples": len(phase_a),
        "spikes_a": spike_a,
        "spikes_b": spike_b,
    }


def run_diagnostic(seed: int, duration_ms: int, warmup_ms: int, coupling: float) -> list[dict]:
    rows = []
    for fa, fb, p, q in CASES:
        for label, weight, fixed in (("uncoupled", 0., False), ("adaptive_gain", coupling, False),
                                     ("fixed_gain", coupling, True)):
            result = measure_case(
                fa, fb, p, q, coupling=weight, seed=seed,
                duration_ms=duration_ms, warmup_ms=warmup_ms, fixed_gain=fixed,
            )
            result["condition"] = label
            rows.append(result)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--duration-ms", type=int, default=2000,
                        help="total unforced oscillator run per condition")
    parser.add_argument("--warmup-ms", type=int, default=500,
                        help="initial interval excluded from the PLV estimate")
    parser.add_argument("--coupling", type=float, default=0.5,
                        help="reciprocal W weight in the coupled condition")
    parser.add_argument("--output", type=Path, default=None,
                        help="optional JSON output path")
    args = parser.parse_args(argv)
    if args.duration_ms < 2 or not (0 <= args.warmup_ms < args.duration_ms):
        parser.error("duration-ms must be >= 2 and warmup-ms must be in [0, duration-ms)")
    if not math.isfinite(args.coupling) or args.coupling <= 0:
        parser.error("coupling must be positive")

    if args.output is not None and args.output.exists():
        parser.error("choose a fresh output path")
    torch.set_num_threads(1)
    rows = run_diagnostic(args.seed, args.duration_ms, args.warmup_ms, args.coupling)
    print("Empirical locking diagnostic (PLV 0..1; compare coupled with uncoupled):")
    for row in rows:
        plv = "undefined" if row["plv"] is None else f"{row['plv']:.3f}"
        print(
            f"  {row['frequency_a_hz']:g}:{row['frequency_b_hz']:g} Hz "
            f"{row['condition']:13s} PLV={plv} "
            f"samples={row['valid_phase_samples']} spikes=({row['spikes_a']},{row['spikes_b']})"
        )
    print("Interpretation is empirical and configuration-specific; no locking threshold is assumed.")
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        artifact = {
            "schema": "nsr.arnold_locking/2",
            "seed": args.seed,
            "duration_ms": args.duration_ms,
            "warmup_ms": args.warmup_ms,
            "coupling": args.coupling,
            "environment": environment_fingerprint(),
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p)
                              for p in (Path(__file__).resolve(), ROOT / "symplectic_rf.py")},
            "results": rows,
        }
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(artifact, output, indent=2, allow_nan=False)
            output.write("\n")
        print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
