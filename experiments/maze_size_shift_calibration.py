"""Size-shift calibration for the maze, without touching held-out layouts.

Problem: linear policies trained on 7x7 dev layouts score much higher on 7x7 dev than on the 9x9 held-out layouts.
This script measures how much of that gap is the size and layout shift, using 9x9 CALIBRATION layouts generated
from seeds 300 upward. Those seeds are disjoint from the dev seeds (100-103) and the held-out seeds (200-207), and
their wall-grid hashes are checked against both sets. The held-out split is never read.

Training: all four dev layouts (7x7). Test: four calibration layouts (9x9), 50 seeds each. Random is run on the same
episodes for the margin. The same ridge and feature definitions as experiments/maze_linear_history.py.

Run from the repository root:
    python experiments/maze_size_shift_calibration.py --histories 1 4 8 --output experiments/results/maze_size_shift_calib.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M
import experiments.maze_linear_history as H

CALIB_SEEDS = range(300, 420)
N_CALIB = 16


def calibration_layouts() -> list[M.Layout]:
    held_hashes = {l.sha256 for l in M.held_layouts()}
    dev_hashes = {l.sha256 for l in M.dev_layouts()}
    out: list[M.Layout] = []
    seen: set[str] = set()
    for seed in CALIB_SEEDS:
        layout = M.make_layout(seed, 9, "calib")
        h = layout.sha256
        if h in held_hashes or h in dev_hashes or h in seen:
            continue
        seen.add(h)
        out.append(layout)
        if len(out) == N_CALIB:
            break
    if len(out) < N_CALIB:
        raise RuntimeError("could not draw enough disjoint 9x9 calibration layouts")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--histories", type=int, nargs="+", default=[1, 4, 8])
    p.add_argument("--radius", type=int, default=3)
    p.add_argument("--output", type=Path, default=Path("experiments/results/maze_size_shift_calib.jsonl"))
    args = p.parse_args(argv)
    dev = M.dev_layouts()
    calib = calibration_layouts()
    rows: list[dict[str, Any]] = []
    for k in args.histories:
        X, y = H.collect(dev, args.radius, k)
        W = H.fit_ridge(X, y)
        per_layout = [H.run_policy(W, layout, args.radius, k) for layout in calib]
        rnd = [H.random_rate(layout) for layout in calib]
        success = sum(per_layout) / len(per_layout)
        random_mean = sum(rnd) / len(rnd)
        row = {
            "record_type": "maze_size_shift_calibration", "split": "calib9x9", "train_split": "dev7x7",
            "held_out_read": False, "scent_radius": args.radius, "history_k": k,
            "success": success, "random": random_mean, "margin_over_random": success - random_mean,
            "per_layout_success": per_layout, "calib_layout_ids": [l.layout_id for l in calib],
            "episodes_per_layout": len(H.SEEDS), "max_decisions": M.MAX_DECISIONS,
        }
        rows.append(row)
        print(f"k={k} radius={args.radius} train=dev7x7 test=calib9x9 success={success:.3f} "
              f"random={random_mean:.3f} margin={success - random_mean:+.3f} "
              f"per_layout={[round(v, 3) for v in per_layout]}", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for r in rows:
            out.write(json.dumps(r, sort_keys=True) + "\n")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
