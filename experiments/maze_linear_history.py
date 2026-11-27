"""Linear policy over bounded observation history: leave-one-layout-out on DEV layouts only.

A ridge classifier maps the last k observations (concatenated, padded at the episode start) to one of four moves.
Training data: BFS-oracle rollouts from every dev (start, goal) pair on the three training layouts. Test: the
held-out dev layout's episodes (same seeds as maze_calibration.py), rotating over all four layouts.

This is the linear class (same as the linear matched controls) with bounded memory added as extra input channels.
A linear function generalises across layouts where a lookup table cannot. Dev only; held-out is not touched.

Run from the repository root:
    python experiments/maze_linear_history.py --histories 1 4 8 --radius 3 --output experiments/results/maze_linear_history_dev.jsonl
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

SEEDS = list(range(50))
LAMBDA = 1.0


def open_cells(layout: M.Layout) -> list[tuple[int, int]]:
    return [(r, c) for r in range(layout.size) for c in range(layout.size) if M.is_open(layout, r, c)]


def window_features(hist: list[list[float]], k: int) -> list[float]:
    window = hist[-k:]
    pad = [window[0]] * (k - len(window))
    feats: list[float] = []
    for obs in pad + window:
        feats.extend(obs)
    return feats


def collect(layouts: list[M.Layout], radius: int, k: int) -> tuple[torch.Tensor, torch.Tensor]:
    xs: list[list[float]] = []
    ys: list[int] = []
    for layout in layouts:
        cells = open_cells(layout)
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
                    xs.append(window_features(hist, k))
                    ys.append(a)
                    pos, _ = M.step_position(layout, pos, a)
    X = torch.tensor(xs, dtype=torch.float32)
    y = torch.tensor(ys, dtype=torch.long)
    return X, y


def fit_ridge(X: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    Y = torch.nn.functional.one_hot(y, 4).float()
    A = X.T @ X + LAMBDA * torch.eye(X.shape[1])
    return torch.linalg.solve(A, X.T @ Y)


def run_policy(W: torch.Tensor, layout: M.Layout, radius: int, k: int) -> float:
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
            x = torch.tensor([window_features(hist, k)], dtype=torch.float32)
            a = int((x @ W).argmax(dim=1))
            pos, _ = M.step_position(layout, pos, a)
        wins += int(success or pos == goal)
    return wins / len(SEEDS)


def random_rate(layout: M.Layout) -> float:
    gen = torch.Generator().manual_seed(12345)
    wins = 0
    for seed in SEEDS:
        start, goal = M.episode_positions(layout, seed)
        pos = start
        success = False
        for _ in range(M.MAX_DECISIONS):
            if pos == goal:
                success = True
                break
            a = int(torch.randint(0, 4, (1,), generator=gen))
            pos, _ = M.step_position(layout, pos, a)
        wins += int(success or pos == goal)
    return wins / len(SEEDS)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--histories", type=int, nargs="+", default=[1, 4, 8])
    p.add_argument("--radius", type=int, default=3)
    p.add_argument("--output", type=Path, default=Path("experiments/results/maze_linear_history_dev.jsonl"))
    args = p.parse_args(argv)
    layouts = M.dev_layouts()
    rows: list[dict[str, Any]] = []
    for k in args.histories:
        per_layout = []
        rnd_per_layout = []
        for i, held in enumerate(layouts):
            train = [l for j, l in enumerate(layouts) if j != i]
            X, y = collect(train, args.radius, k)
            W = fit_ridge(X, y)
            per_layout.append(run_policy(W, held, args.radius, k))
            rnd_per_layout.append(random_rate(held))
        success = sum(per_layout) / len(per_layout)
        rnd = sum(rnd_per_layout) / len(rnd_per_layout)
        row = {
            "record_type": "maze_linear_history", "split": "dev", "protocol": "leave_one_layout_out",
            "scent_radius": args.radius, "history_k": k, "features": k * 11,
            "success": success, "random": rnd, "margin_over_random": success - rnd,
            "per_layout_success": per_layout, "episodes_per_layout": len(SEEDS),
            "max_decisions": M.MAX_DECISIONS, "ridge_lambda": LAMBDA,
        }
        rows.append(row)
        print(f"k={k} radius={args.radius} success={success:.3f} random={rnd:.3f} "
              f"margin={success - rnd:+.3f} per_layout={[round(v, 3) for v in per_layout]}", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for r in rows:
            out.write(json.dumps(r, sort_keys=True) + "\n")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
