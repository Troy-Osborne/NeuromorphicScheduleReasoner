"""Readout-only supervised pipeline for the tempo-class task (step 1 of the application plan).

The substrate is a FIXED reservoir: no growth, no metabolism, no weight updates. Only a linear readout is fitted.
Trials are the same tempo-class signals used by experiments/tempo_reference_baselines.py (100 ms window, four
carriers at 54/57/60/63 Hz, white noise at a stated SNR). Each trial starts from a reset substrate.

Feature sets (both fitted by ridge regression on standardised features, lambda chosen by 5-fold CV on train):
  pool_features   four alpha-weighted pool RMS values, one per class carrier. This is what the decoder sees.
  node_features   per-node RMS over the window for every node slot (dead slots are zero). Reservoir readout.
  oracle_fourier  control: the four Goertzel powers of the raw signal, fed through the same readout. These contain
                  the class information by construction, so this validates the readout chain. If it does not decode,
                  the pipeline is broken and no substrate result from it can be trusted.

Baselines are computed on the same test trials: Goertzel (no training) and the no-growth resonator bank (no
training). Chance is 0.25; majority-class is reported too.

Input routing is broadcast (every node is driven by the signal). Under anchor routing, non-anchor nodes are
starved (see docs/growth_selectivity_application_status.md), which would make this task a routing test, not a
readout test. Anchor routing is therefore a separate, later condition.

Run from the repository root:
    python experiments/tempo_readout_only.py --seeds 0 1 2 --output experiments/results/tempo_readout_only.jsonl
"""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
from experiments.frequency_shift_task import _reset_probe_state
from experiments.tempo_reference_baselines import (
    CLASSES_HZ, FS_HZ, goertzel_scores, resonator_scores, make_signals, wilson,
)

WINDOW_MS = 100
SNRS_DB = (0.0, -10.0, -20.0)
N_TRAIN = 300
N_TEST = 150
DRIVE_AMPLITUDE = 0.85          # saturating: destroys frequency selectivity (see docs); 0.05 is the tested regime
POOL_HALF_WIDTH_HZ = 1.49
LAMBDAS = (1e-3, 1e-2, 1e-1, 1.0, 10.0, 100.0)
CV_FOLDS = 5


def build_reservoir(seed: int, seeded_carriers: bool = False) -> MorphogeneticSubstrate:
    """Fixed substrate: standard macro clones, broadcast routing, no growth, no metabolism.

    seeded_carriers=True is a CONTROL, not growth: it re-tunes existing live CON nodes so that each class
    carrier (54/57/60/63 Hz) has the same number of nodes, leaving every other property unchanged. It asks whether
    the readout can decode when the carriers the task needs are present. It is not a claim about growth.
    """
    torch.manual_seed(seed)
    cfg = dict(T.CFG, onset_mode="zgate", input_routing="broadcast", snr_mode="legacy")
    substrate = MorphogeneticSubstrate(cfg)
    with contextlib.redirect_stdout(None):
        substrate.instantiate_macro_clones(3, 8)
    if seeded_carriers:
        con = torch.where((substrate.caste == CASTE_CON) & (substrate.alpha > 0.1))[0].tolist()
        per_class = max(1, len(con) // len(CLASSES_HZ))
        for k, f in enumerate(CLASSES_HZ):
            for idx in con[k * per_class:(k + 1) * per_class]:
                substrate.omega[idx] = 2.0 * math.pi * f / 1000.0
    return substrate


DRIVE_AMPLITUDE_RUN = DRIVE_AMPLITUDE


def respond(substrate: MorphogeneticSubstrate, signals: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Run each trial from a reset state. Returns node features [n, N] and pool features [n, 4]."""
    n = signals.shape[0]
    node = torch.zeros(n, substrate.N)
    pool = torch.zeros(n, len(CLASSES_HZ))
    hz = substrate.omega * 1000.0 / (2.0 * math.pi)
    live = (substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)
    masks = [live & ((hz - f).abs() <= POOL_HALF_WIDTH_HZ) for f in CLASSES_HZ]
    for i in range(n):
        _reset_probe_state(substrate)
        acc = torch.zeros(substrate.N)
        for t in range(WINDOW_MS):
            substrate.step_oscillators(DRIVE_AMPLITUDE_RUN * float(signals[i, t]))
            acc += substrate.x.square() + substrate.y.square()
        rms = torch.sqrt(acc / WINDOW_MS)
        node[i] = rms
        for k, m in enumerate(masks):
            pool[i, k] = float(rms[m].mean()) if bool(m.any()) else 0.0
    return node, pool


def _standardise(train: torch.Tensor, other: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    mu = train.mean(dim=0)
    sd = train.std(dim=0)
    sd = torch.where(sd > 1e-9, sd, torch.ones_like(sd))
    return (train - mu) / sd, (other - mu) / sd


def ridge_fit(x: torch.Tensor, y: torch.Tensor, lam: float) -> torch.Tensor:
    n_feat = x.shape[1]
    y1 = torch.nn.functional.one_hot(y, len(CLASSES_HZ)).float()
    a = x.T @ x + lam * torch.eye(n_feat)
    return torch.linalg.solve(a, x.T @ y1)


def ridge_predict(x: torch.Tensor, w: torch.Tensor) -> torch.Tensor:
    return (x @ w).argmax(dim=1)


def fit_readout(train_x: torch.Tensor, train_y: torch.Tensor, test_x: torch.Tensor) -> tuple[torch.Tensor, float]:
    """Choose lambda by 5-fold CV on train, refit on all train, return test predictions and chosen lambda."""
    g = torch.Generator().manual_seed(0)
    perm = torch.randperm(train_x.shape[0], generator=g)
    folds = torch.chunk(perm, CV_FOLDS)
    best_lam, best_acc = LAMBDAS[0], -1.0
    for lam in LAMBDAS:
        correct = 0
        for k in range(CV_FOLDS):
            val = folds[k]
            tr = torch.cat([folds[j] for j in range(CV_FOLDS) if j != k])
            xtr, xval = _standardise(train_x[tr], train_x[val])
            w = ridge_fit(xtr, train_y[tr], lam)
            correct += int((ridge_predict(xval, w) == train_y[val]).sum())
        acc = correct / train_x.shape[0]
        if acc > best_acc:
            best_lam, best_acc = lam, acc
    xtr, xte = _standardise(train_x, test_x)
    w = ridge_fit(xtr, train_y, best_lam)
    return ridge_predict(xte, w), best_lam


def evaluate(seed: int, snr_db: float, substrate: MorphogeneticSubstrate, reservoir: str = "fixed") -> list[dict[str, Any]]:
    gen = torch.Generator().manual_seed(seed * 100000 + int(-snr_db) * 10 + 900)
    x_all, y_all = make_signals(N_TRAIN + N_TEST, snr_db, WINDOW_MS, gen)
    x_tr, y_tr = x_all[:N_TRAIN], y_all[:N_TRAIN]
    x_te, y_te = x_all[N_TRAIN:], y_all[N_TRAIN:]

    node_tr, pool_tr = respond(substrate, x_tr)
    node_te, pool_te = respond(substrate, x_te)

    results = []
    majority = int(torch.bincount(y_te, minlength=len(CLASSES_HZ)).argmax())
    majority_acc = float((y_te == majority).float().mean())

    def record(method: str, pred: torch.Tensor, extra: dict[str, Any] | None = None) -> None:
        k = int((pred == y_te).sum())
        lo, hi = wilson(k, N_TEST)
        rec = {
            "record_type": "tempo_readout_only",
            "seed": int(seed), "snr_db": float(snr_db), "window_ms": WINDOW_MS,
            "method": method, "reservoir": reservoir, "trials": N_TEST, "correct": k, "accuracy": k / N_TEST,
            "wilson95": [lo, hi],
        }
        if extra:
            rec.update(extra)
        results.append(rec)

    pred_pool, lam_pool = fit_readout(pool_tr, y_tr, pool_te)
    record("substrate_pool_readout", pred_pool, {"lambda": lam_pool})
    pred_node, lam_node = fit_readout(node_tr, y_tr, node_te)
    record("substrate_node_readout", pred_node, {"lambda": lam_node,
                                                 "live_nodes": int(((substrate.caste == CASTE_CON)
                                                                    & (substrate.alpha > 0.1)).sum())})
    oracle_tr, oracle_te = goertzel_scores(x_tr), goertzel_scores(x_te)
    oracle_pred, lam_oracle = fit_readout(oracle_tr, y_tr, oracle_te)
    record("oracle_fourier_readout", oracle_pred, {"lambda": lam_oracle})
    record("goertzel", goertzel_scores(x_te).argmax(dim=1))
    record("resonator", resonator_scores(x_te).argmax(dim=1))
    record("majority_class", torch.full_like(y_te, majority), {"majority_accuracy": majority_acc})
    return results


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--output", type=Path, default=Path("experiments/results/tempo_readout_only.jsonl"))
    p.add_argument("--drive-amplitude", type=float, default=DRIVE_AMPLITUDE,
                   help="drive scale into the substrate; 0.85 saturates, weaker keeps frequency selectivity")
    p.add_argument("--seeded-carriers", action="store_true",
                   help="control: pre-tune live nodes to the class carriers (not growth)")
    args = p.parse_args(argv)
    global DRIVE_AMPLITUDE_RUN
    DRIVE_AMPLITUDE_RUN = float(args.drive_amplitude)
    reservoir = ("seeded_carriers" if args.seeded_carriers else "fixed") + f"_drive{DRIVE_AMPLITUDE_RUN:g}"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for seed in args.seeds:
        substrate = build_reservoir(seed, seeded_carriers=args.seeded_carriers)
        for snr in SNRS_DB:
            recs = evaluate(seed, snr, substrate, reservoir=reservoir)
            records.extend(recs)
            summary = " ".join(f"{r['method']}={r['accuracy']:.3f}" for r in recs)
            print(f"seed={seed} snr={snr:+.0f}dB {summary}", flush=True)
    with args.output.open("w", encoding="utf-8") as out:
        for rec in records:
            out.write(json.dumps(rec, sort_keys=True) + "\n")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
