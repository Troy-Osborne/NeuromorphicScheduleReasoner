"""Fair linear memory control for the substrate arms (docs/maze_memory_interface.md).

The substrate keeps state across decisions and forgets it at a measured per-decision retention (about 0.40, from
tests/test_maze_memory_interface.py; the formula gave 0.63 and was wrong). The matching linear control keeps an
exponentially filtered observation: f_t = alpha * f_{t-1} + obs_t, alpha = 0.40. Memory horizon and input are
therefore matched to the substrate, with no oscillator dynamics.

Training: BFS-oracle rollouts on the four dev layouts (7x7). Test: 16 calibration layouts (9x9), seeds 300 upward.
Held-out is not read. Compared with the memoryless control (k=1) and a 4-observation window (k=4) from
experiments/maze_size_shift_calibration.py.

Run from the repository root:
    python experiments/maze_filter_control.py --alpha 0.40 --output experiments/results/maze_filter_control_calib16.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M
import experiments.maze_linear_history as H
import experiments.maze_size_shift_calibration as CAL

SEEDS = H.SEEDS
LAMBDA = H.LAMBDA


def filtered_features(obs_seq: list[list[float]], alpha: float) -> list[float]:
    """Exponentially filtered observation at the current decision (the last element of obs_seq)."""
    f = [0.0] * 11
    for obs in obs_seq:
        f = [alpha * a + b for a, b in zip(f, obs)]
    return f


def collect(layouts: list[M.Layout], radius: int, alpha: float) -> tuple[torch.Tensor, torch.Tensor]:
    xs: list[list[float]] = []
    ys: list[int] = []
    for layout in layouts:
        cells = H.open_cells(layout)
        for start in cells:
            for goal in cells:
                if start == goal:
                    continue
                pos = start
                hist: list[list[float]] = []
                for _ in range(M.MAX_DECISIONS):
                    if pos == goal:
                        break
                    a = M.oracle_action(layout, pos, goal)
                    if a is None:
                        break
                    hist.append(M.encode_observation(layout, pos, goal, scent_radius=radius))
                    xs.append(filtered_features(hist, alpha))
                    ys.append(a)
                    pos, _ = M.step_position(layout, pos, a)
    return torch.tensor(xs, dtype=torch.float32), torch.tensor(ys, dtype=torch.long)


def run_policy(W: torch.Tensor, layout: M.Layout, radius: int, alpha: float) -> float:
    wins = 0
    for seed in SEEDS:
        start, goal = M.episode_positions(layout, seed)
        pos = start
        hist: list[list[float]] = []
        success = False
        for _ in range(M.MAX_DECISIONS):
            if pos == goal:
                success = True
                break
            hist.append(M.encode_observation(layout, pos, goal, scent_radius=radius))
            x = torch.tensor([filtered_features(hist, alpha)], dtype=torch.float32)
            a = int((x @ W).argmax(dim=1))
            pos, _ = M.step_position(layout, pos, a)
        wins += int(success or pos == goal)
    return wins / len(SEEDS)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--alpha", type=float, default=0.40)
    p.add_argument("--radius", type=int, default=3)
    p.add_argument("--output", type=Path, default=Path("experiments/results/maze_filter_control_calib16.jsonl"))
    args = p.parse_args(argv)
    dev = M.dev_layouts()
    calib = CAL.calibration_layouts()
    X, y = collect(dev, args.radius, args.alpha)
    W = H.fit_ridge(X, y)
    per_layout = [run_policy(W, layout, args.radius, args.alpha) for layout in calib]
    rnd = [H.random_rate(layout) for layout in calib]
    success = sum(per_layout) / len(per_layout)
    random_mean = sum(rnd) / len(rnd)
    row: dict[str, Any] = {
        "record_type": "maze_filter_control", "split": "calib9x9", "train_split": "dev7x7",
        "held_out_read": False, "control": "linear_filter", "alpha": args.alpha,
        "measured_substrate_retention_per_decision": 0.40, "scent_radius": args.radius,
        "success": success, "random": random_mean, "margin_over_random": success - random_mean,
        "per_layout_success": per_layout, "calib_layout_ids": [l.layout_id for l in calib],
        "episodes_per_layout": len(SEEDS), "max_decisions": M.MAX_DECISIONS, "ridge_lambda": LAMBDA,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        out.write(json.dumps(row, sort_keys=True) + "\n")
    print(f"linear_filter alpha={args.alpha} success={success:.3f} random={random_mean:.3f} "
          f"margin={success - random_mean:+.3f}", flush=True)
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
