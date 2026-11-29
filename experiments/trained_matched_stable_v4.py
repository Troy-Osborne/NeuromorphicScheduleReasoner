"""Paired tempo training with bounded recurrent weights and explicit stability checks."""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import torch
import torch.nn.functional as F

from experiments import matched_tempo_v3 as previous
from experiments.experiment_batch import write
from experiments.run_environment import environment_fingerprint, file_sha256

ROOT = Path(__file__).resolve().parents[1]
WEIGHT_BUDGET = .015
CARRIER_BOUNDS_HZ = (36., 69.)
DAMPING_BOUNDS = (9.4, 50.)


@torch.no_grad()
def project(model):
    model.omega.clamp_(*(math.tau * f for f in CARRIER_BOUNDS_HZ))
    model.gamma_raw.clamp_(*(math.log(math.expm1(v)) for v in DAMPING_BOUNDS))
    norm = torch.linalg.vector_norm(model.W)
    model.W.mul_((WEIGHT_BUDGET / norm.clamp_min(WEIGHT_BUDGET)))


def initial_state(seed, n_osc):
    model = previous.new_model(previous.paired_model(seed, n_osc), n_osc, False)
    project(model)
    return {key: value.detach().clone() for key, value in model.state_dict().items()}


def train(state, n_osc, nonlinear, signals, labels, epochs, rate):
    model = previous.new_model(state, n_osc, nonlinear)
    optimizer = torch.optim.Adam(model.parameters(), lr=rate)
    losses = []
    for _ in range(epochs):
        optimizer.zero_grad()
        loss = F.cross_entropy(model(signals), labels)
        if not torch.isfinite(loss):
            raise FloatingPointError("nonfinite paired training loss")
        loss.backward()
        if not all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()):
            raise FloatingPointError("nonfinite paired training gradient")
        optimizer.step()
        project(model)
        losses.append(float(loss.detach()))
    radius = previous.local_pole_radius(model)
    if not math.isfinite(radius) or radius >= 1.:
        raise FloatingPointError(f"unstable fitted local recurrence: pole radius {radius}")
    return model.eval(), losses, radius


def run(seed, snr_db, window_ms, n_train, n_test, n_osc, epochs, rates):
    signals, labels, actual, signal_power, noise_power = previous.dataset(seed, snr_db, window_ms, n_train + n_test)
    state = initial_state(seed, n_osc)
    state_hash = previous.tensor_hash(state)
    n_val = n_train // 4
    record = previous.data_record(signals, labels, actual, signal_power, noise_power, n_train)
    results = {}
    for name, nonlinear in (("linear", False), ("tanh", True)):
        validation = {}
        for rate in rates:
            model, _, _ = train(state, n_osc, nonlinear, signals[n_val:n_train], labels[n_val:n_train], epochs, rate)
            validation[rate] = int((previous.predict(model, signals[:n_val]) == labels[:n_val]).sum())
        best = max(rates, key=lambda rate: (validation[rate], -rate))
        model, losses, radius = train(state, n_osc, nonlinear, signals[:n_train], labels[:n_train], epochs, best)
        results[name] = previous.outcome(
            previous.predict(model, signals[n_train:]), labels[n_train:],
            initial_sha256=state_hash, validation_correct={str(k): v for k, v in validation.items()},
            selected_lr=best, losses=losses, local_pole_radius=radius,
            recurrent_frobenius=float(model.W.detach().norm()),
            weights_sha256=previous.tensor_hash(model.state_dict()),
        )
    results["projection"] = previous.outcome(previous.projection_scores(signals[n_train:]).argmax(1), labels[n_train:])
    return {**record, "seed": seed, "initial_sha256": state_hash, "validation_indices": list(range(n_val)),
            "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    parser.add_argument("--snr", type=float, default=-10.)
    parser.add_argument("--window-ms", type=int, default=333)
    parser.add_argument("--n-train", type=int, default=200)
    parser.add_argument("--n-test", type=int, default=100)
    parser.add_argument("--n-osc", type=int, default=16)
    parser.add_argument("--epochs", type=int, default=16)
    parser.add_argument("--rates", nargs="+", type=float, default=[.003, .01])
    args = parser.parse_args()
    if args.output.exists() or len(set(args.seeds)) != len(args.seeds) or len(set(args.rates)) != len(args.rates):
        parser.error("use a fresh output path and unique seeds and rates")
    if args.n_train < 8 or min(args.window_ms, args.n_test, args.n_osc, args.epochs) < 1:
        parser.error("invalid dataset or model size")
    if not math.isfinite(args.snr) or any(not math.isfinite(rate) or rate <= 0 for rate in args.rates):
        parser.error("use finite SNR and positive finite learning rates")
    torch.set_num_threads(1)
    results = []
    for seed in args.seeds:
        row = run(seed, args.snr, args.window_ms, args.n_train, args.n_test, args.n_osc, args.epochs, args.rates)
        results.append(row)
        print(seed, {name: value["accuracy"] for name, value in row["results"].items()}, flush=True)
    paths = ("experiments/trained_matched_stable_v4.py", "experiments/matched_tempo_v3.py",
             "experiments/trained_specialist_gate.py", "experiments/tempo_reference_baselines.py")
    write(args.output, {
        "schema": "nsr.trained_matched_stable/4", "environment": environment_fingerprint(),
        "source_sha256": {name: file_sha256(ROOT / name) for name in paths},
        "configuration": {"window_ms": args.window_ms, "n_train": args.n_train, "n_test": args.n_test,
                          "n_osc": args.n_osc, "epochs": args.epochs, "rates": args.rates, "snr_db": args.snr,
                          "seeds": args.seeds, "recurrent_frobenius_cap": WEIGHT_BUDGET,
                          "carrier_bounds_hz": CARRIER_BOUNDS_HZ, "damping_bounds": DAMPING_BOUNDS},
        "records": results,
    })


if __name__ == "__main__":
    main()
