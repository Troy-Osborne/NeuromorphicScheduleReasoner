"""Matched linear control for the tempo readout (decides whether the substrate contributes).

For each seed, build the same fixed reservoir the substrate experiment uses, take each node's carrier and damping
exactly as the substrate assigns them, then replace the substrate dynamics with purely linear, uncoupled damped
resonators driven by the same signal. Features are the same per-node quadrature powers, read out by the same ridge
readout, on the same trials (the trial generator is identical to tempo_readout_only.py).

If the substrate contributes beyond a linear filter bank, the substrate row should beat this control on matched
trials. If they match, the substrate's nonlinearity and coupling add nothing for this task.

Run from the repository root:
    python experiments/linear_matched_control.py --seeds 0 1 2 --window-ms 333 --snrs 0 -10 --n-train 200 --n-test 100 \
        --output experiments/results/linear_matched_win333.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import experiments.tempo_readout_only as R
from experiments.tempo_reference_baselines import CLASSES_HZ, FS_HZ, make_signals, wilson


def linear_quadrature_features(substrate, signals: torch.Tensor, drive: float) -> torch.Tensor:
    """Linear uncoupled resonators with each node's own carrier and damping. Returns [n, N*4] quadrature powers."""
    omega_ms = substrate.omega.detach().clone().float()             # rad per ms (dt = 1 ms)
    b_per_s = torch.tensor([float(substrate._damping_rate(float(w))) for w in omega_ms], dtype=torch.float32)
    rate = torch.complex(b_per_s / 1000.0, omega_ms)                 # decay (b<0) and rotation per ms
    gain = torch.exp(rate)                                           # [N]
    n, T = signals.shape
    z = torch.zeros(n, substrate.N, dtype=torch.complex64)
    traj = torch.zeros(n, T, substrate.N)
    for t in range(T):
        z = z * gain.to(torch.complex64)[None, :] + drive * signals[:, t:t + 1].to(torch.complex64)
        traj[:, t, :] = z.real
    t_s = torch.arange(T, dtype=torch.float32) / FS_HZ
    feats = []
    for f in CLASSES_HZ:
        c = torch.cos(2 * math.pi * f * t_s)
        s = torch.sin(2 * math.pi * f * t_s)
        cr = (traj * c[None, :, None]).sum(dim=1)
        sn = (traj * s[None, :, None]).sum(dim=1)
        feats.append((cr.square() + sn.square()) * (2.0 / T) ** 2)
    return torch.stack(feats, dim=2).reshape(n, -1)                  # node-major, class-minor


def run(seed: int, snr_db: float, window_ms: int, n_train: int, n_test: int, drive: float) -> list[dict[str, Any]]:
    substrate = R.build_reservoir(seed)
    gen = torch.Generator().manual_seed(seed * 100000 + int(-snr_db) * 10 + 900 + window_ms)
    x_all, y_all = make_signals(n_train + n_test, snr_db, window_ms, gen)
    x_tr, y_tr = x_all[:n_train], y_all[:n_train]
    x_te, y_te = x_all[n_train:], y_all[n_train:]
    q_tr = linear_quadrature_features(substrate, x_tr, drive)
    q_te = linear_quadrature_features(substrate, x_te, drive)
    pred, lam = R.fit_readout(q_tr, y_tr, q_te)
    k = int((pred == y_te).sum())
    lo, hi = wilson(k, n_test)
    return [{
        "record_type": "linear_matched_control", "signal_protocol": "tempo_power_calibrated_v2", "seed": int(seed), "snr_db": float(snr_db),
        "window_ms": int(window_ms), "method": "linear_matched_quadrature", "trials": int(n_test),
        "correct": k, "accuracy": k / n_test, "wilson95": [lo, hi], "lambda": lam,
        "drive_amplitude": float(drive), "features": int(q_tr.shape[1]),
    }]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--window-ms", type=int, default=333)
    p.add_argument("--snrs", type=float, nargs="+", default=[0.0, -10.0])
    p.add_argument("--n-train", type=int, default=200)
    p.add_argument("--n-test", type=int, default=100)
    p.add_argument("--drive-amplitude", type=float, default=0.05)
    p.add_argument("--output", type=Path, default=Path("experiments/results/linear_matched_v2.jsonl"))
    args = p.parse_args(argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for seed in args.seeds:
        for snr in args.snrs:
            recs = run(seed, snr, args.window_ms, args.n_train, args.n_test, args.drive_amplitude)
            records.extend(recs)
            print(f"seed={seed} snr={snr:+.0f}dB linear_matched={recs[0]['accuracy']:.3f}", flush=True)
    with args.output.open("x", encoding="utf-8") as out:
        for rec in records:
            out.write(json.dumps(rec, sort_keys=True) + "\n")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
