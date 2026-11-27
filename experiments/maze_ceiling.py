"""Ceiling analysis for maze observation policies (dev layouts only; upper bounds, not claims).

Question: how much can any policy that sees only the observation contract clear?

  memoryless_table   For every observation key (the 11-channel tuple) take the majority BFS action over all
                     (position, goal) pairs in the dev layouts that produce that key. This is the best deterministic
                     memoryless policy for the uniform state distribution. In-sample by construction: it is a ceiling.
  history_table_k    Same, but the key is the last k observations (own history, padded at the start). Tests whether
                     bounded memory of the agent's own observations lifts the ceiling. Labels come from BFS rollouts
                     of the oracle, so this is a ceiling for oracle-trajectory-consistent history policies.

Evaluation uses the dev episodes (the same seeds as maze_calibration.py, 50 seeds per layout), so the numbers are
directly comparable with the calibration table. Both are in-sample ceilings and must not be reported as held-out results.

Run from the repository root:
    python experiments/maze_ceiling.py --output experiments/results/maze_ceiling_dev.jsonl
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M

SEEDS = list(range(50))


def open_cells(layout: M.Layout) -> list[tuple[int, int]]:
    return [(r, c) for r in range(layout.size) for c in range(layout.size) if M.is_open(layout, r, c)]


def fit_memoryless(layouts: list[M.Layout], scent_radius: int) -> dict[tuple, int]:
    votes: dict[tuple, collections.Counter] = collections.defaultdict(collections.Counter)
    for layout in layouts:
        cells = open_cells(layout)
        for pos in cells:
            for goal in cells:
                if pos == goal:
                    continue
                key = (tuple(M.encode_observation(layout, pos, goal, scent_radius=scent_radius)),)  # same format as evaluate
                a = M.oracle_action(layout, pos, goal)
                if a is not None:
                    votes[key][a] += 1
    return {k: c.most_common(1)[0][0] for k, c in votes.items()}


def fit_history(layouts: list[M.Layout], scent_radius: int, k: int) -> dict[tuple, int]:
    votes: dict[tuple, collections.Counter] = collections.defaultdict(collections.Counter)
    for layout in layouts:
        cells = open_cells(layout)
        for pos0 in cells:
            for goal in cells:
                if pos0 == goal:
                    continue
                pos = pos0
                hist: list[tuple] = []
                for _ in range(M.MAX_DECISIONS):
                    if pos == goal:
                        break
                    obs = tuple(M.encode_observation(layout, pos, goal, scent_radius=scent_radius))
                    hist.append(obs)
                    window = tuple(hist[-k:])
                    key = (window[0],) * (k - len(window)) + window
                    a = M.oracle_action(layout, pos, goal)
                    if a is None:
                        break
                    votes[key][a] += 1
                    pos, _ = M.step_position(layout, pos, a)
    return {k_: c.most_common(1)[0][0] for k_, c in votes.items()}


def evaluate(table: dict[tuple, int], layouts: list[M.Layout], scent_radius: int, k: int) -> dict[str, Any]:
    wins = 0
    total = 0
    unseen = 0
    steps = 0
    for layout in layouts:
        for seed in SEEDS:
            start, goal = M.episode_positions(layout, seed)
            pos = start
            hist: list[tuple] = []
            success = False
            for _ in range(M.MAX_DECISIONS):
                if pos == goal:
                    success = True
                    break
                obs = tuple(M.encode_observation(layout, pos, goal, scent_radius=scent_radius))
                hist.append(obs)
                window = tuple(hist[-k:])
                key = (window[0],) * (k - len(window)) + window
                if key not in table:
                    unseen += 1
                    break
                pos, _ = M.step_position(layout, pos, table[key])
                steps += 1
            wins += int(success or pos == goal)
            total += 1
    return {"success": wins / total, "episodes": total, "unseen_keys_terminations": unseen}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--radii", type=int, nargs="+", default=[3, 6])
    p.add_argument("--histories", type=int, nargs="+", default=[1, 4])
    p.add_argument("--output", type=Path, default=Path("experiments/results/maze_ceiling_dev.jsonl"))
    args = p.parse_args(argv)
    layouts = M.dev_layouts()
    rows: list[dict[str, Any]] = []
    for radius in args.radii:
        for k in args.histories:
            # Leave-one-layout-out inside dev: fit on three dev layouts, test on the fourth, rotate.
            # In-sample numbers are not reported: a table keyed on wall history can memorise a layout.
            wins = 0
            total = 0
            unseen = 0
            key_counts = []
            for i, held in enumerate(layouts):
                train = [l for j, l in enumerate(layouts) if j != i]
                table = fit_memoryless(train, radius) if k == 1 else fit_history(train, radius, k)
                key_counts.append(len(table))
                res = evaluate(table, [held], radius, k)
                wins += round(res["success"] * res["episodes"])
                total += res["episodes"]
                unseen += res["unseen_keys_terminations"]
            row = {
                "record_type": "maze_ceiling", "split": "dev", "protocol": "leave_one_layout_out",
                "scent_radius": radius, "history_k": k, "table_sizes": key_counts,
                "success": wins / total, "episodes": total, "unseen_keys_terminations": unseen,
                "max_decisions": M.MAX_DECISIONS,
            }
            rows.append(row)
            print(f"radius={radius} history_k={k} success={row['success']:.3f} episodes={total} "
                  f"unseen_terminations={unseen} table_sizes={key_counts}", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for r in rows:
            out.write(json.dumps(r, sort_keys=True) + "\n")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
