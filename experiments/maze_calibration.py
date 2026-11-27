"""Maze calibration (protocol v3 candidate). Uses DEV layouts only. Never touches held-out layouts.

Purpose: find an episode budget and scent radius at which a fixed, unsupervised reference policy (the spatial centroid
control) clears random by the agreed margin (10 percentage points), so that a substrate arm compared against it can
show a contribution or its absence. Settings are chosen here and then frozen; the held-out claim run uses the frozen
setting once.

The centroid control needs no training, so choosing its setting on dev layouts cannot leak held-out information.
Oracle is reported for context: it is the ceiling, and a setting where the oracle itself fails is not usable.

Run from the repository root:
    python experiments/maze_calibration.py --seeds 0 1 2 3 4 5 6 7 8 9 --output experiments/results/maze_calibration_dev.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M
import benchmark_maze as B

MARGIN = 0.10
SEEDS_DEFAULT = list(range(50))   # 4 dev layouts x 50 seeds = 200 episodes per arm
BUDGETS = (40, 80, 160)
RADII = (3, 6, 18)


def success_rate(arm: str, layouts, seeds, max_decisions: int, scent_radius: int, bfs=None) -> float:
    wins = 0
    total = 0
    for layout in layouts:
        for seed in seeds:
            rec = B.run_episode(arm, {"kind": arm, "name": arm}, layout, seed, bfs,
                                max_decisions=max_decisions, scent_radius=scent_radius)
            wins += int(rec["success"])
            total += 1
    return wins / total


def explorer_success(layouts, seeds, max_decisions: int, scent_radius: int) -> float:
    """Unsupervised memory explorer. Uses only the observation (wall bits, clamped scent) and its own visit counts.
    With the scent visible it moves along the scent sign when that step is open; otherwise it moves to the open
    neighbour it has visited least. No goal coordinates are read. Deterministic given the layout and seed."""
    wins = 0
    total = 0
    for layout in layouts:
        for seed in seeds:
            start, goal = M.episode_positions(layout, seed)
            pos = start
            visits = {pos: 1}
            success = False
            for _ in range(max_decisions):
                if pos == goal:
                    success = True
                    break
                obs = M.encode_observation(layout, pos, goal, scent_radius=scent_radius)
                walls = obs[:8]
                # NEIGHBOUR_ORDER gives the index of each neighbour's wall bit; map N, E, S, W through it.
                open_by_action = [walls[M.NEIGHBOUR_ORDER.index(M.DELTAS[a])] == 0.0 for a in M.ACTIONS]
                dx, dy = obs[8], obs[9]
                preferred = []
                if dy > 0:
                    preferred.append(M.ACTIONS.index("S"))
                if dy < 0:
                    preferred.append(M.ACTIONS.index("N"))
                if dx > 0:
                    preferred.append(M.ACTIONS.index("E"))
                if dx < 0:
                    preferred.append(M.ACTIONS.index("W"))
                choice = None
                for a in preferred:
                    if open_by_action[a]:
                        choice = a
                        break
                if choice is None:
                    candidates = [a for a in range(4) if open_by_action[a]]
                    if not candidates:
                        break
                    choice = min(candidates, key=lambda a: visits.get(M.step_position(layout, pos, a)[0], 0))
                pos, _ = M.step_position(layout, pos, choice)
                visits[pos] = visits.get(pos, 0) + 1
            wins += int(success or pos == goal)
            total += 1
    return wins / total


def wilson_halfwidth(p: float, n: int, z: float = 1.96) -> float:
    if n == 0:
        return float("nan")
    return z * math.sqrt(max(p * (1 - p), 1e-12) / n + z * z / (4 * n * n)) / (1 + z * z / n)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, nargs="+", default=SEEDS_DEFAULT)
    ap.add_argument("--output", type=Path, default=Path("experiments/results/maze_calibration_dev.jsonl"))
    args = ap.parse_args(argv)
    layouts = M.dev_layouts()
    n_per_setting = len(layouts) * len(args.seeds)
    rows: list[dict[str, Any]] = []
    for budget in BUDGETS:
        for radius in RADII:
            rnd = success_rate("random", layouts, args.seeds, budget, radius)
            cen = success_rate("linear_centroid", layouts, args.seeds, budget, radius)
            ora = success_rate("oracle", layouts, args.seeds, budget, radius)
            margin = cen - rnd
            se = math.sqrt(rnd * (1 - rnd) / n_per_setting + cen * (1 - cen) / n_per_setting)
            ci_low = margin - 1.96 * se
            row = {
                "record_type": "maze_calibration", "split": "dev", "protocol": "v3-candidate",
                "max_decisions": budget, "scent_radius": radius, "episodes_per_arm": n_per_setting,
                "random": rnd, "linear_centroid": cen, "oracle": ora,
                "centroid_minus_random": margin,
                "centroid_halfwidth95": wilson_halfwidth(cen, n_per_setting),
                "centroid_minus_random_ci_low": ci_low,
                "clears_margin": bool(margin >= MARGIN and ci_low > 0.0),
                "oracle_usable": bool(ora >= 0.9),
            }
            # Reference only (memory explorer; not a claim control, see docs/maze_calibration.md).
            row["explorer"] = explorer_success(layouts, args.seeds, budget, radius)
            rows.append(row)
            print(f"budget={budget:3d} radius={radius:2d} random={rnd:.3f} centroid={cen:.3f} explorer={row['explorer']:.3f} "
                  f"oracle={ora:.3f} margin={margin:+.3f} ci_low={ci_low:+.3f} clears={row['clears_margin']} usable={row['oracle_usable']}",
                  flush=True)
    viable = [r for r in rows if r["clears_margin"] and r["oracle_usable"]]
    # Prefer the setting closest to the current protocol (smallest budget, then smallest radius) among viable ones.
    chosen = min(viable, key=lambda r: (r["max_decisions"], r["scent_radius"])) if viable else None
    summary = {"record_type": "maze_calibration_summary", "margin": MARGIN, "chosen": chosen,
               "viable_settings": [(r["max_decisions"], r["scent_radius"]) for r in viable]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for r in rows + [summary]:
            out.write(json.dumps(r, sort_keys=True) + "\n")
    print("chosen:", None if chosen is None else (chosen["max_decisions"], chosen["scent_radius"]))
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
