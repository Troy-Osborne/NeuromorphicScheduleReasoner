"""Maze navigation benchmark, protocol v2 (docs/maze_benchmark_spec_v2.md).

Arms
  random                      uniform N/E/S/W.
  oracle_bfs                  shortest-path upper bound (not a competitor).
  linear_matched_centroid     hand-set linear scoring of the 11-channel observation (unsupervised, no training).
  linear_matched_bfs          ridge readout of the same 11-channel observation, trained on dev layouts with BFS
                              labels. Supervised imitation, declared as such.
  C1..C5                      substrate factorial. Observation time-multiplexed into the sensory anchors
                              (input_routing='anchors'); decision read by the spatial_centroid decoder.

Every episode is a (layout, seed) pair; arms are paired on the same manifest. Output: one JSONL record per episode.
Stage-scale runs are costly for the substrate arms (about 100 steps per decision, up to 40 decisions); use --episodes
or a subset of layouts for timing checks first.

Run from the repository root:
    python benchmark_maze.py --arms random oracle_bfs --split held --seeds 0 --output results/maze_timing.jsonl
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable

import torch

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M
import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON

PROTOCOL = "maze_benchmark_v2"
DRIVE_AMPLITUDE = 0.05          # weak-drive regime (docs/tempo_readout_only_findings.md)
READ_LAST_MS = 50
FILTER_ALPHA = 0.40         # matched to measured substrate retention per decision
SUBSTRATE_MAX_DELAY_MS = 35     # bridge-latency budget used by the compiled organism

ARMS: dict[str, dict[str, Any]] = {
    "random": {"kind": "random"},
    "oracle_bfs": {"kind": "oracle"},
    "linear_matched_centroid": {"kind": "linear_centroid", "supervision_mode": "none"},
    "linear_matched_filter": {"kind": "linear_filter", "alpha": 0.40, "supervision_mode": "supervised_bfs"},
    "linear_matched_bfs": {"kind": "linear_bfs", "supervision_mode": "supervised_bfs"},
    "C1_static_zero": {"kind": "substrate", "max_forks_per_tick": 0, "axonal_delay_init": "zero",
                       "delay_mutation_ms": 0, "snr_mode": "legacy"},
    "C2_static_fixedrandom": {"kind": "substrate", "max_forks_per_tick": 0, "axonal_delay_init": "uniform",
                              "delay_mutation_ms": 0, "snr_mode": "legacy"},
    "C3_growth_zero": {"kind": "substrate", "max_forks_per_tick": 4, "axonal_delay_init": "zero",
                       "delay_mutation_ms": 0, "snr_mode": "legacy"},
    "C4_growth_fixedrandom": {"kind": "substrate", "max_forks_per_tick": 4, "axonal_delay_init": "uniform",
                              "delay_mutation_ms": 0, "snr_mode": "legacy"},
    "C5_growth_inherit_mutated": {"kind": "substrate", "max_forks_per_tick": 4, "axonal_delay_init": "uniform",
                                  "delay_mutation_ms": 2, "snr_mode": "legacy"},
}

# ---------------- hand-set linear control (unsupervised) ----------------
# Observation indices: walls N=0 NE=1 E=2 SE=3 S=4 SW=5 W=6 NW=7; dx=8; dy=9; bias=10.


def linear_centroid_scores(obs: list[float]) -> list[float]:
    """score = scent toward the direction minus a wall penalty. Linear in the observation."""
    dx, dy = obs[8], obs[9]
    return [
        -dy - 3.0 * obs[0],   # N
        dx - 3.0 * obs[2],    # E
        dy - 3.0 * obs[4],    # S
        -dx - 3.0 * obs[6],   # W
    ]


def argmax_first(scores: list[float]) -> int:
    best = 0
    for i in range(1, len(scores)):
        if scores[i] > scores[best]:
            best = i
    return best


# ---------------- BFS-trained ridge control (supervised imitation) ----------------


def fit_bfs_ridge(dev: list[M.Layout], lam: float = 1.0) -> torch.Tensor:
    xs, ys = [], []
    for layout in dev:
        open_cells = [(r, c) for r in range(layout.size) for c in range(layout.size) if M.is_open(layout, r, c)]
        for pos in open_cells:
            for goal in open_cells:
                if pos == goal:
                    continue
                a = M.oracle_action(layout, pos, goal)
                if a is None:
                    continue
                xs.append(M.encode_observation(layout, pos, goal))
                ys.append(a)
    x = torch.tensor(xs, dtype=torch.float32)
    y1 = torch.nn.functional.one_hot(torch.tensor(ys), 4).float()
    a = x.T @ x + lam * torch.eye(x.shape[1])
    return torch.linalg.solve(a, x.T @ y1)


# ---------------- substrate arm ----------------


def build_substrate(arm: dict[str, Any], seed: int) -> MorphogeneticSubstrate:
    torch.manual_seed(seed)
    cfg = dict(
        T.CFG, onset_mode="zgate", input_routing="anchors", snr_mode=arm["snr_mode"],
        fork_offsets_hz=(3.0, 6.0, 9.0), max_forks_per_tick=int(arm["max_forks_per_tick"]),
        max_axonal_delay_ms=SUBSTRATE_MAX_DELAY_MS, axonal_delay_init=arm["axonal_delay_init"],
        delay_mutation_ms=int(arm["delay_mutation_ms"]), elig_presynaptic="delivered",
    )
    s = MorphogeneticSubstrate(cfg)
    with contextlib.redirect_stdout(None):
        s.instantiate_macro_clones(3, 8)
    s._fork_total = 0
    return s


DIRECTIONS = {  # morph coordinates (x = column, y = row): N=(0,-1) E=(1,0) S=(0,1) W=(-1,0)
    0: (0.0, -1.0), 1: (1.0, 0.0), 2: (0.0, 1.0), 3: (-1.0, 0.0),
}


def spatial_centroid_action(s: MorphogeneticSubstrate) -> int | None:
    """Unsupervised decoder. Weight each live node by alpha * rms over the last READ_LAST_MS ms, project its
    colony-centred position onto N/E/S/W, and pick the direction with the largest total projection.
    Returns None (no_action) if the best total projection is below 1e-3."""
    live = (s.caste == CASTE_CON) & (s.alpha > 0.1)
    if not bool(live.any()):
        return None
    idx = torch.where(live)[0]
    coords = s.morph_coords[idx, :2]
    centred = coords - coords.mean(dim=0, keepdim=True)
    norm = centred.norm(dim=1, keepdim=True).clamp(min=1e-9)
    unit = centred / norm
    weight = s.alpha[idx] * s._read_rms[idx]
    scores = []
    for a in range(4):
        d = torch.tensor(DIRECTIONS[a], dtype=torch.float32)
        scores.append(float((weight[:, None] * unit * d[None, :]).sum(dim=1).sum()))
    best = argmax_first(scores)
    if scores[best] < 1e-3:
        return None
    return best


def substrate_decision(s: MorphogeneticSubstrate, obs: list[float], growth: bool) -> int | None:
    drive = M.time_multiplex(obs, amplitude=DRIVE_AMPLITUDE)
    acc = torch.zeros(s.N)
    for t in range(M.DECISION_MS):
        s.step_oscillators(float(drive[t]))
        if t >= M.DECISION_MS - READ_LAST_MS:
            acc += s.x.square() + s.y.square()
    s._read_rms = torch.sqrt(acc / READ_LAST_MS)
    if growth:
        with contextlib.redirect_stdout(None):
            _, _, n_forks = s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
        s._fork_total += int(n_forks)
        s._err_accum.zero_()
        s._err_count = 0
    return spatial_centroid_action(s)


# ---------------- episodes ----------------


def run_episode(arm_name: str, arm: dict[str, Any], layout: M.Layout, seed: int,
                bfs_policy: torch.Tensor | None, max_decisions: int = M.MAX_DECISIONS,
                scent_radius: int = M.SCENT_RADIUS, filter_policy: torch.Tensor | None = None) -> dict[str, Any]:
    start, goal = M.episode_positions(layout, seed)
    pos = start
    actions: list[int | None] = []
    positions = [pos]
    collisions = 0
    no_action = 0
    substrate = build_substrate(arm, seed) if arm["kind"] == "substrate" else None
    rng = torch.Generator().manual_seed(seed * 7919 + 13)
    t0 = time.perf_counter()
    decisions = 0
    filt = [0.0] * 11
    for _ in range(max_decisions):
        if pos == goal:
            break
        obs = M.encode_observation(layout, pos, goal, scent_radius=scent_radius)
        if arm["kind"] == "linear_filter":
            alpha = float(arm["alpha"])
            filt = [alpha * a + b for a, b in zip(filt, obs)]
        kind = arm["kind"]
        if kind == "random":
            a: int | None = int(torch.randint(0, 4, (1,), generator=rng))
        elif kind == "oracle":
            a = M.oracle_action(layout, pos, goal)
        elif kind == "linear_centroid":
            a = argmax_first(linear_centroid_scores(obs))
        elif kind == "linear_filter":
            assert filter_policy is not None
            a = int((torch.tensor([filt], dtype=torch.float32) @ filter_policy).argmax(dim=1))
        elif kind == "linear_bfs":
            assert bfs_policy is not None
            a = int((torch.tensor([obs], dtype=torch.float32) @ bfs_policy).argmax(dim=1))
        elif kind == "substrate":
            a = substrate_decision(substrate, obs, growth=int(arm["max_forks_per_tick"]) > 0)
        else:
            raise ValueError(kind)
        decisions += 1
        actions.append(a)
        if a is None:
            no_action += 1
            positions.append(pos)
            continue
        pos, collided = M.step_position(layout, pos, a)
        collisions += int(collided)
        positions.append(pos)
    elapsed = time.perf_counter() - t0
    rec = {
        "protocol": PROTOCOL, "record_type": "maze_episode", "arm": arm_name, "kind": arm["kind"],
        "layout_id": layout.layout_id, "split": layout.split, "layout_sha256": layout.sha256,
        "seed": int(seed), "start": list(start), "goal": list(goal),
        "actions": [("none" if a is None else M.ACTIONS[a]) for a in actions],
        "positions": [list(p) for p in positions],
        "success": bool(pos == goal), "decisions": decisions, "collisions": collisions,
        "no_action_count": no_action,
        "oracle_steps": M.bfs_distance(layout, start, goal),
        "decoder_mode": "spatial_centroid" if kind == "substrate" else kind,
        "supervision_mode": arm.get("supervision_mode", "none"),
        "snr_mode": arm.get("snr_mode", "n/a"),
        "elig_presynaptic": "delivered" if kind == "substrate" else "n/a",
        "wall_seconds": round(elapsed, 3),
    }
    if substrate is not None:
        live = (substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)
        rec["live_nodes_final"] = int(live.sum())
        rec["forks_total"] = int(substrate._fork_total)
    rec["config"] = {k: v for k, v in arm.items() if k != "kind"}
    rec["config_hash"] = hashlib.sha256(json.dumps(rec["config"], sort_keys=True).encode()).hexdigest()[:16]
    return rec


def source_hashes() -> dict[str, str]:
    out = {}
    for name in ("benchmark_maze.py", "maze_env.py", "symplectic_rf.py"):
        out[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arms", nargs="+", default=list(ARMS), choices=list(ARMS))
    p.add_argument("--split", choices=["dev", "held", "held2"], default="held")
    p.add_argument("--layouts", nargs="*", default=None, help="layout ids; default = all in the split")
    p.add_argument("--seeds", type=int, nargs="+", default=[0])
    p.add_argument("--output", type=Path, default=Path("experiments/results/maze_v2.jsonl"))
    p.add_argument("--resume", action="store_true",
                   help="append to --output and skip (arm, layout, seed) triples already recorded there")
    args = p.parse_args(argv)

    dev = M.dev_layouts()
    held = M.held_layouts()
    held2 = M.held2_layouts()
    M.check_disjoint(dev, held)
    M.check_disjoint(dev, held2)
    M.check_disjoint(held, held2)
    layouts = {"dev": dev, "held": held, "held2": held2}[args.split]
    if args.layouts:
        layouts = [l for l in layouts if l.layout_id in set(args.layouts)]

    bfs_policy = None
    if "linear_matched_bfs" in args.arms:
        bfs_policy = fit_bfs_ridge(dev)     # trained on dev only, for every split
    filter_policy = None
    if "linear_matched_filter" in args.arms:
        import experiments.maze_filter_control as FC
        import experiments.maze_linear_history as HL
        X, y = FC.collect(dev, M.SCENT_RADIUS, FILTER_ALPHA)
        filter_policy = HL.fit_ridge(X, y)  # dev only

    hashes = source_hashes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    total = len(args.arms) * len(layouts) * len(args.seeds)
    done = 0
    recorded: set[tuple[str, str, int]] = set()
    if args.resume and args.output.exists():
        for line in args.output.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                recorded.add((r["arm"], r["layout_id"], int(r["seed"])))
        print(f"resume: {len(recorded)} episodes already recorded, skipping them", flush=True)
    with args.output.open("a" if args.resume else "w", encoding="utf-8") as out:
        for arm_name in args.arms:
            arm = ARMS[arm_name]
            for layout in layouts:
                for seed in args.seeds:
                    if (arm_name, layout.layout_id, int(seed)) in recorded:
                        done += 1
                        continue
                    rec = run_episode(arm_name, arm, layout, seed, bfs_policy, filter_policy=filter_policy)
                    rec["source_hashes"] = hashes
                    out.write(json.dumps(rec, sort_keys=True) + "\n")
                    out.flush()
                    done += 1
                    print(f"[{done}/{total}] {arm_name:26s} {layout.layout_id:10s} seed={seed} "
                          f"success={rec['success']} decisions={rec['decisions']} "
                          f"no_action={rec['no_action_count']} wall={rec['wall_seconds']}s", flush=True)
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
