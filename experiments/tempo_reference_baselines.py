"""Reference baselines for a small tempo-class application.

Task: a 1-second signal (1 kHz sampling) contains one tone at one of four classes (54, 57, 60, 63 Hz, the same
carriers as the action pools) with random phase, plus white Gaussian noise at a set SNR. Output the class.

Baselines (no substrate, no growth):
  goertzel      Goertzel / single-bin DFT power at each class frequency; argmax. Classical optimum for a known
                tone in white noise (matched filter for a fixed frequency and unknown phase).
  resonator     Bank of four damped complex resonators at the class frequencies, run over the signal; argmax of
                RMS over the final 500 ms. Same readout style as the substrate probe, with no growth and no
                learning. This is the no-growth reference for the substrate.

Protocol: paired by seed, identical signals for every method, accuracy with a Wilson 95% interval over trials.
The substrate, once run on the same task, should be compared against these numbers, not against chance.

Run from the repository root:
    python experiments/tempo_reference_baselines.py --trials 400 --output experiments/results/tempo_baselines.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import torch

CLASSES_HZ = (54.0, 57.0, 60.0, 63.0)
FS_HZ = 1000.0
WINDOW_MS = (100, 200, 333, 1000)   # 100 ms is the substrate decision window; 333 ms ~ 1/3 Hz resolution
RESONATOR_DAMPING_PER_S = 3.0      # decay of each resonator; ~0.33 s time constant
READOUT_TAIL_MS = 500
SNRS_DB = (0.0, -10.0, -20.0, -30.0)


def make_signals(n_trials: int, snr_db: float, window_ms: int, gen: torch.Generator) -> tuple[torch.Tensor, torch.Tensor]:
    """Return signals [n_trials, T] and labels [n_trials]."""
    t = torch.arange(window_ms, dtype=torch.float32) / FS_HZ
    labels = torch.randint(0, len(CLASSES_HZ), (n_trials,), generator=gen)
    freqs = torch.tensor(CLASSES_HZ, dtype=torch.float32)[labels]
    phases = 2 * math.pi * torch.rand(n_trials, generator=gen)
    tone = torch.sin(2 * math.pi * freqs[:, None] * t[None, :] + phases[:, None])
    # Expected noise power relative to actual finite-window tone power.
    # Realised noise power varies per Gaussian draw.
    noise_std = tone.square().mean(dim=1, keepdim=True).sqrt() * 10 ** (-snr_db / 20.0)
    noise = noise_std * torch.randn(n_trials, window_ms, generator=gen)
    return tone + noise, labels


def goertzel_scores(x: torch.Tensor) -> torch.Tensor:
    t = torch.arange(x.shape[1], dtype=torch.float32) / FS_HZ
    scores = []
    for f in CLASSES_HZ:
        c = (x * torch.cos(2 * math.pi * f * t)).sum(dim=1)
        s = (x * torch.sin(2 * math.pi * f * t)).sum(dim=1)
        scores.append(c * c + s * s)
    return torch.stack(scores, dim=1)


def resonator_scores(x: torch.Tensor) -> torch.Tensor:
    """Damped complex resonators, Euler-stepped at FS. Score = RMS of |z| over the last READOUT_TAIL_MS."""
    dt = 1.0 / FS_HZ
    n, T = x.shape
    z = torch.zeros(n, len(CLASSES_HZ), dtype=torch.complex64)
    rates = torch.tensor([complex(-RESONATOR_DAMPING_PER_S, 2 * math.pi * f) for f in CLASSES_HZ],
                         dtype=torch.complex64)
    decay = torch.exp(rates * dt)
    tail = min(READOUT_TAIL_MS, T // 2)
    tail_start = T - tail
    acc = torch.zeros(n, len(CLASSES_HZ))
    kept = 0
    for step in range(T):
        z = z * decay[None, :] + dt * x[:, step:step + 1].to(torch.complex64)
        if step >= tail_start:
            acc += z.abs() ** 2
            kept += 1
    return torch.sqrt(acc / kept)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def run(seed: int, n_trials: int) -> list[dict[str, Any]]:
    records = []
    for window_ms in WINDOW_MS:
      for snr_db in SNRS_DB:
        gen = torch.Generator().manual_seed(seed * 100000 + window_ms * 100 + int(-snr_db) + 7)
        x, y = make_signals(n_trials, snr_db, window_ms, gen)
        for name, scores in (("goertzel", goertzel_scores(x)), ("resonator", resonator_scores(x))):
            pred = scores.argmax(dim=1)
            k = int((pred == y).sum())
            lo, hi = wilson(k, n_trials)
            records.append({
                "record_type": "tempo_reference_baseline",
                "protocol": "tempo_power_calibrated_v2",
                "seed": int(seed),
                "window_ms": int(window_ms),
                "snr_db": float(snr_db),
                "method": name,
                "trials": int(n_trials),
                "correct": k,
                "accuracy": k / n_trials,
                "wilson95": [lo, hi],
            })
    return records


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--trials", type=int, default=400)
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--output", type=Path, default=Path("experiments/results/tempo_baselines_v2.jsonl"))
    args = p.parse_args(argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for seed in args.seeds:
        records.extend(run(seed, args.trials))
    with args.output.open("x", encoding="utf-8") as out:
        for rec in records:
            out.write(json.dumps(rec, sort_keys=True) + "\n")
    print(f"{'window':>7} {'snr_db':>7} {'goertzel':>9} {'resonator':>10}   (accuracy, mean over seeds)")
    for window_ms in WINDOW_MS:
        for snr in SNRS_DB:
            row = []
            for method in ("goertzel", "resonator"):
                vals = [r["accuracy"] for r in records if r["window_ms"] == window_ms
                        and r["snr_db"] == snr and r["method"] == method]
                row.append(sum(vals) / len(vals))
            print(f"{window_ms:7d} {snr:7.1f} {row[0]:9.3f} {row[1]:10.3f}")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
