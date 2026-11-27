"""First gate (docs/substrate_decision.md, section 3; approved wording in docs/invariant_decisions.md).

Trained damped oscillatory specialist (nonlinear) versus trained linear model of identical architecture, both
trained by gradient descent on their own task only (no gradient crosses specialists). Tempo-class task, paired
seeds, same trials for both models.

Pass criterion: specialist accuracy >= linear accuracy on every seed, and higher on average, at the stated SNR.

Architecture: N damped oscillators (state x, y per oscillator, semi-implicit Euler, dt = 1 ms).
    y <- y + dt * ( -omega^2 * x - gamma * y + omega^2 * g( W x + U s(t) + bias ) )   (forcing in acceleration units)
    x <- x + dt * y
  omega: learnable, initialised across the class band (42-63 Hz).
  gamma: learnable, constrained positive (damping), initialised at 9.4 per second (matches the substrate's bandwidth mode).
  g: tanh for the nonlinear specialist; identity for the linear baseline. Everything else is identical.
Readout: each oscillator's quadrature power at its own (learnable) carrier, log-compressed, into a linear layer,
cross-entropy loss. Energy (time-averaged x^2) was tried first and gave chance-level training for both models: it
discards frequency, the same failure as the RMS readout in docs/tempo_readout_only_findings.md.

Run from the repository root:
    python experiments/trained_specialist_gate.py --seeds 0 1 2 --window-ms 333 --snr -10 --output experiments/results/specialist_gate_win333_snr-10.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.tempo_reference_baselines import CLASSES_HZ, FS_HZ, make_signals, wilson


class DampedOscillatorNet(nn.Module):
    def __init__(self, n_osc: int = 64, nonlinear: bool = True, dt: float = 1e-3, n_classes: int = 4):
        super().__init__()
        self.nonlinear = nonlinear
        self.dt = dt
        freqs = torch.linspace(min(CLASSES_HZ) - 6.0, max(CLASSES_HZ) + 6.0, n_osc)  # cover the band with margin
        self.omega = nn.Parameter(2 * math.pi * freqs)                              # rad/s
        self.gamma_raw = nn.Parameter(torch.full((n_osc,), math.log(math.expm1(9.4))))
        self.W = nn.Parameter(0.01 * torch.randn(n_osc, n_osc))
        self.U = nn.Parameter(0.1 * torch.randn(n_osc))
        self.bias = nn.Parameter(torch.zeros(n_osc))
        self.readout = nn.Linear(n_osc, n_classes)

    def gamma(self) -> torch.Tensor:
        return F.softplus(self.gamma_raw)                                           # always positive: damped

    def forward(self, s: torch.Tensor) -> torch.Tensor:
        b, T = s.shape
        n = self.omega.shape[0]
        x = torch.zeros(b, n, device=s.device)
        y = torch.zeros(b, n, device=s.device)
        xs = []
        w2 = self.omega.square()
        gam = self.gamma()
        for t in range(T):
            pre = x @ self.W.T + self.U[None, :] * s[:, t:t + 1] + self.bias[None, :]
            drive = torch.tanh(pre) if self.nonlinear else pre
            # forcing is expressed in acceleration units (scaled by omega^2) so position responses are O(1)
            y = y + self.dt * (-w2[None, :] * x - gam[None, :] * y + w2[None, :] * drive)
            x = x + self.dt * y
            xs.append(x)
        traj = torch.stack(xs, dim=1)                                    # [b, T, n]
        t_s = torch.arange(T, device=s.device, dtype=s.dtype) * self.dt  # seconds
        ang = self.omega[None, :] * t_s[:, None]                          # [T, n] rad
        c = (traj * torch.cos(ang)[None]).sum(dim=1)                     # [b, n]
        sn = (traj * torch.sin(ang)[None]).sum(dim=1)
        power = (c.square() + sn.square()) * (2.0 / T) ** 2
        feats = torch.log(power + 1e-6)
        return self.readout(feats)


def train_and_test(model: DampedOscillatorNet, x_tr, y_tr, x_te, y_te, epochs: int, lr: float) -> dict[str, Any]:
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    losses = []
    for _ in range(epochs):
        opt.zero_grad()
        loss = F.cross_entropy(model(x_tr), y_tr)
        loss.backward()
        opt.step()
        losses.append(float(loss))
    model.eval()
    with torch.no_grad():
        pred = model(x_te).argmax(dim=1)
        train_pred = model(x_tr).argmax(dim=1)
    model.train()
    k = int((pred == y_te).sum())
    n = y_te.shape[0]
    lo, hi = wilson(k, n)
    return {
        "test_accuracy": k / n, "wilson95": [lo, hi], "correct": k, "trials": n,
        "train_accuracy": float((train_pred == y_tr).float().mean()),
        "final_train_loss": losses[-1], "first_train_loss": losses[0],
    }


def run(seed: int, snr_db: float, window_ms: int, n_train: int, n_test: int, epochs: int, lr_grid: tuple[float, ...],
        n_osc: int) -> list[dict[str, Any]]:
    """Both models choose lr on a validation split carved from the TRAINING trials, then retrain on all training
    trials and are tested once. Test trials are never used for any choice."""
    gen = torch.Generator().manual_seed(seed * 100000 + int(-snr_db) * 10 + 900 + window_ms)
    x_all, y_all = make_signals(n_train + n_test, snr_db, window_ms, gen)
    x_tr, y_tr = x_all[:n_train], y_all[:n_train]
    x_te, y_te = x_all[n_train:], y_all[n_train:]
    n_val = n_train // 4
    x_fit, y_fit = x_tr[n_val:], y_tr[n_val:]
    x_val, y_val = x_tr[:n_val], y_tr[:n_val]
    out = []
    for name, nonlinear in (("trained_oscillator", True), ("trained_linear", False)):
        val_scores = {}
        for lr in lr_grid:
            torch.manual_seed(seed * 17 + (1 if nonlinear else 2))
            model = DampedOscillatorNet(n_osc=n_osc, nonlinear=nonlinear)
            r = train_and_test(model, x_fit, y_fit, x_val, y_val, epochs, lr)
            val_scores[lr] = r["test_accuracy"]          # 'test' here means the validation split
        best_lr = max(lr_grid, key=lambda v: (val_scores[v], -v))
        torch.manual_seed(seed * 17 + (1 if nonlinear else 2))
        model = DampedOscillatorNet(n_osc=n_osc, nonlinear=nonlinear)
        res = train_and_test(model, x_tr, y_tr, x_te, y_te, epochs, best_lr)
        out.append({
            "record_type": "specialist_gate", "signal_protocol": "tempo_power_calibrated_v2", "seed": int(seed), "snr_db": float(snr_db),
            "window_ms": int(window_ms), "model": name, "n_osc": n_osc, "epochs": epochs,
            "lr_grid": list(lr_grid), "selected_lr": best_lr,
            "validation_accuracy_by_lr": {str(k): v for k, v in val_scores.items()},
            "gamma_mean_final": float(model.gamma().mean()), **res,
        })
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--window-ms", type=int, default=333)
    p.add_argument("--snr", type=float, default=-10.0)
    p.add_argument("--n-train", type=int, default=200)
    p.add_argument("--n-test", type=int, default=100)
    p.add_argument("--epochs", type=int, default=150)
    p.add_argument("--lr-grid", type=float, nargs="+", default=[3e-3, 1e-2])
    p.add_argument("--n-osc", type=int, default=64)
    p.add_argument("--output", type=Path, default=Path("experiments/results/specialist_gate_v2.jsonl"))
    args = p.parse_args(argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for seed in args.seeds:
        recs = run(seed, args.snr, args.window_ms, args.n_train, args.n_test, args.epochs, tuple(args.lr_grid), args.n_osc)
        records.extend(recs)
        line = " ".join(f"{r['model']}={r['test_accuracy']:.3f}(train {r['train_accuracy']:.2f})" for r in recs)
        print(f"seed={seed} snr={args.snr:+.0f}dB {line}", flush=True)
    with args.output.open("x", encoding="utf-8") as out:
        for rec in records:
            out.write(json.dumps(rec, sort_keys=True) + "\n")
    osc = [r["test_accuracy"] for r in records if r["model"] == "trained_oscillator"]
    lin = [r["test_accuracy"] for r in records if r["model"] == "trained_linear"]
    per_seed_ok = all(o >= l for o, l in zip(osc, lin))
    mean_ok = sum(osc) > sum(lin)
    print(f"oscillator mean={sum(osc)/len(osc):.3f} linear mean={sum(lin)/len(lin):.3f} "
          f"per_seed_ge={per_seed_ok} mean_higher={mean_ok} GATE={'PASS' if (per_seed_ok and mean_ok) else 'FAIL'}")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
