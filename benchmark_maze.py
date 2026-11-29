"""Maze navigation benchmark with matched developmental and history controls.

Arms
  random                      uniform N/E/S/W.
  oracle_bfs                  shortest-path reference with full map and goal access.
  linear_matched_centroid     hand-set linear scoring of the 11-channel observation (unsupervised, no training).
  linear_matched_bfs          ridge readout of the same 11-channel observation, trained on dev layouts with BFS
                              labels. Supervised imitation, declared as such.
  C1..C5                      substrate factorial. Observation time-multiplexed into the sensory anchors
                              (input_routing='anchors'); an optional dev-trained readout compares it with the centroid.

Every episode is a (layout, seed) pair; arms are paired on the same manifest. Output: one JSONL record per episode.
Stage-scale runs are costly for the substrate arms (about 100 steps per decision, up to 40 decisions); use --max-decisions
or a subset of layouts for timing checks first.

Run from the repository root:
    python benchmark_maze.py --arms random oracle_bfs --split held --seeds 0 --output results/maze_timing.jsonl
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import maze_env as M
import test_substrate_fixes as T
from symplectic_rf import MorphogeneticSubstrate, CASTE_CON

from experiments import maze_receipts
from experiments.experiment_batch import lock, read, write
from experiments.run_environment import environment_fingerprint

PROTOCOL = "maze_benchmark_v3"
DRIVE_AMPLITUDE = 0.05          # weak-drive regime (docs/tempo_readout_only_findings.md)
READ_LAST_MS = 50
FILTER_ALPHA = 0.40         # matched to measured substrate retention per decision
SUBSTRATE_MAX_DELAY_MS = 35     # bridge-latency budget used by the compiled organism

ARMS: dict[str, dict[str, Any]] = {
    "random": {"kind": "random"},
    "oracle_bfs": {"kind": "oracle"},
    "linear_matched_centroid": {"kind": "linear_centroid", "supervision_mode": "none"},
    "linear_matched_filter": {"kind": "linear_filter", "alpha": 0.40, "supervision_mode": "supervised_bfs"},
    "linear_matched_history": {"kind": "linear_history", "history": 4, "supervision_mode": "supervised_bfs"},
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
    s._gate_pass_total = 0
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


def read_observation(s: MorphogeneticSubstrate, obs: list[float]) -> torch.Tensor:
    drive = M.time_multiplex(obs, amplitude=DRIVE_AMPLITUDE)
    acc = torch.zeros_like(s.x)
    anchors = s.sensory_mask
    quadrature = []
    for t in range(M.DECISION_MS):
        s.step_oscillators(float(drive[t]))
        if t % M.SLOT_PERIOD_MS == M.SLOT_ACTIVE_MS - 1 and len(quadrature) < 2 * M.N_CHANNELS:
            quadrature.extend((s.x[anchors].mean(), s.y[anchors].mean()))
        if t >= M.DECISION_MS - READ_LAST_MS:
            acc += s.x.square() + s.y.square()
    s._read_rms = torch.sqrt(acc / READ_LAST_MS)
    return torch.stack(quadrature)


def advance_development(s):
    with contextlib.redirect_stdout(None):
        _, gates, forks = s.step_metabolism_and_rewrites(s._err_accum / max(1, s._err_count), reward_rebate=0.5)
    s._fork_total += forks
    s._gate_pass_total += gates
    s._err_accum.zero_()
    s._err_count = 0


def substrate_decision(s: MorphogeneticSubstrate, obs: list[float], growth: bool) -> int | None:
    read_observation(s, obs)
    selected = spatial_centroid_action(s)
    if growth:
        advance_development(s)
    return selected


def ridge_action(features, weights):
    scores = features @ weights
    choices = torch.where(scores == scores.max())[0]
    return int(choices[0]) if len(choices) == 1 else None


def calibrate_substrate_decoder(layouts):
    from experiments.maze_linear_history import fit_ridge

    features, targets, layout_ids = [], [], []
    for layout in layouts:
        for seed in (0, 1, 2):
            s = build_substrate(ARMS["C1_static_zero"], seed)
            pos, goal = M.episode_positions(layout, seed)
            for _ in range(4):
                if pos == goal:
                    break
                action = M.oracle_action(layout, pos, goal)
                observation = M.encode_observation(layout, pos, goal)
                features.append(read_observation(s, observation))
                targets.append(action)
                layout_ids.append(layout.layout_id)
                advance_development(s)
                pos, _ = M.step_position(layout, pos, action)
    x = torch.stack(features)
    # Add a bias while keeping identical feature width across fork budgets.
    x = torch.cat((x, torch.ones((len(x), 1))), dim=1)
    y = torch.tensor(targets)
    assessments = []
    for layout in layouts:
        test = torch.tensor([layout.layout_id == key for key in layout_ids])
        weights = fit_ridge(x[~test], y[~test])
        predicted = [ridge_action(row, weights) for row in x[test]]
        truth = y[test].tolist()
        majority = int(torch.bincount(y[~test], minlength=4).argmax())
        assessments.append({"layout_id": layout.layout_id, "layout_sha256": layout.sha256,
                            "trials": len(truth), "correct": sum(a == b for a, b in zip(predicted, truth)),
                            "majority_correct": truth.count(majority), "predictions": predicted, "expected": truth})
    calibrated = (sum(row["correct"] for row in assessments) > sum(row["majority_correct"] for row in assessments)
                  and len({a for row in assessments for a in row["predictions"] if a is not None}) >= 2)
    return fit_ridge(x, y), {"folds": assessments, "calibrated": calibrated,
                              "scope": "leave-one-layout-out on development maps only"}


# ---------------- episodes ----------------


def run_episode(arm_name: str, arm: dict[str, Any], layout: M.Layout, seed: int,
                bfs_policy: torch.Tensor | None, max_decisions: int = M.MAX_DECISIONS,
                scent_radius: int = M.SCENT_RADIUS, filter_policy: torch.Tensor | None = None,
                history_policy: torch.Tensor | None = None,
                substrate_policy: torch.Tensor | None = None) -> dict[str, Any]:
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
    history = []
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
        elif kind == "linear_history":
            from experiments.maze_linear_history import window_features
            history.append(obs)
            del history[:-arm["history"]]
            features = torch.tensor(window_features(history, arm["history"]), dtype=torch.float32)
            assert history_policy is not None
            a = int((features @ history_policy).argmax())
        elif kind == "linear_bfs":
            assert bfs_policy is not None
            a = int((torch.tensor([obs], dtype=torch.float32) @ bfs_policy).argmax(dim=1))
        elif kind == "substrate":
            if substrate_policy is None:
                a = substrate_decision(substrate, obs, growth=True)
            else:
                features = read_observation(substrate, obs)
                a = ridge_action(torch.cat((features, features.new_ones(1))), substrate_policy)
                advance_development(substrate)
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
        "decoder_mode": (("dev_ridge" if substrate_policy is not None else "spatial_centroid")
                         if kind == "substrate" else kind),
        "supervision_mode": arm.get("supervision_mode", "none"),
        "snr_mode": arm.get("snr_mode", "n/a"),
        "elig_presynaptic": "delivered" if kind == "substrate" else "n/a",
        "wall_seconds": round(elapsed, 3),
    }
    if substrate is not None:
        live = (substrate.caste == CASTE_CON) & (substrate.alpha > 0.1)
        rec["live_nodes_final"] = int(live.sum())
        rec["forks_total"] = int(substrate._fork_total)
        rec["gate_passes"] = int(substrate._gate_pass_total)
        rec["development_ticks"] = int(substrate.dev_tick_count)
    rec["config"] = {k: v for k, v in arm.items() if k != "kind"}
    rec["config_hash"] = hashlib.sha256(json.dumps(rec["config"], sort_keys=True).encode()).hexdigest()[:16]
    return rec


def source_hashes() -> dict[str, str]:
    out = {}
    for name in ("benchmark_maze.py", "maze_env.py", "symplectic_rf.py", "test_substrate_fixes.py",
                 "experiments/maze_receipts.py", "experiments/maze_linear_history.py",
                 "experiments/maze_filter_control.py", "experiments/run_environment.py"):
        out[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arms", nargs="+", default=list(ARMS), choices=list(ARMS))
    p.add_argument("--split", choices=["dev", "held", "held2", "fresh"], default="dev")
    p.add_argument("--layouts", nargs="*", default=None, help="layout ids; default = all in the split")
    p.add_argument("--fresh-layout-seeds", nargs="+", type=int, help="predeclared new layout seeds for --split fresh")
    p.add_argument("--layout-size", type=int, choices=(M.DEV_SIZE, M.HELD_SIZE),
                   help="explicit size for --split fresh")
    p.add_argument("--seeds", type=int, nargs="+", default=[0])
    p.add_argument("--output", type=Path, default=Path("experiments/results/maze_v3.jsonl"))
    p.add_argument("--resume", action="store_true", help="resume an exactly matching prospective manifest")
    p.add_argument("--max-decisions", type=int, default=M.MAX_DECISIONS)
    p.add_argument("--decoder", choices=("dev_ridge", "spatial_centroid"), default="dev_ridge")
    p.add_argument("--supersedes", type=Path, help="record the fingerprint of the earlier run this output replaces")
    args = p.parse_args(argv)

    dev = M.dev_layouts()
    held = M.held_layouts()
    held2 = M.held2_layouts()
    M.check_disjoint(dev, held)
    M.check_disjoint(dev, held2)
    M.check_disjoint(held, held2)
    if args.split == "fresh":
        if args.layout_size is None or not args.fresh_layout_seeds:
            p.error("fresh layouts require --layout-size and --fresh-layout-seeds")
        layouts = [M.make_layout(seed, args.layout_size, "fresh") for seed in args.fresh_layout_seeds]
        prior = {layout.sha256 for layout in dev + held + held2} | M.calibration_pool_hashes()
        hashes = {layout.sha256 for layout in layouts}
        if hashes & prior or len(hashes) != len(layouts):
            p.error("fresh layout hashes must be distinct from each other and recorded pools")
    else:
        if args.fresh_layout_seeds or args.layout_size is not None:
            p.error("fresh-layout options require --split fresh")
        layouts = {"dev": dev, "held": held, "held2": held2}[args.split]
    if args.layouts is not None:
        selected = set(args.layouts)
        known = {layout.layout_id for layout in layouts}
        if not selected or len(selected) != len(args.layouts) or not selected <= known:
            p.error("choose unique layouts from the selected split")
        layouts = [layout for layout in layouts if layout.layout_id in selected]
    if len(set(args.arms)) != len(args.arms) or len(set(args.seeds)) != len(args.seeds):
        p.error("arms and seeds must be unique")
    if args.max_decisions < 1:
        p.error("max-decisions must be positive")

    torch.set_num_threads(1)
    path = maze_receipts.manifest_path(args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    lock_folder = args.output.with_name(args.output.name + ".state")
    lock_folder.mkdir(exist_ok=True)
    try:
        with lock(lock_folder):
            return collect_run(args, layouts, dev, path)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        p.error(str(exc))


def collect_run(args, layouts, dev, manifest_file):
    if args.supersedes is not None and args.supersedes.resolve() == args.output.resolve():
        raise ValueError("choose a new output when superseding an earlier run")
    supersedes = ({"file": args.supersedes.name, "sha256": hashlib.sha256(args.supersedes.read_bytes()).hexdigest()}
                  if args.supersedes is not None else None)
    bfs_policy = fit_bfs_ridge(dev) if "linear_matched_bfs" in args.arms else None
    filter_policy = history_policy = substrate_policy = calibration = None
    if args.output.exists() and not args.resume:
        raise FileExistsError(f"choose a fresh output path: {args.output}")
    if args.resume and not manifest_file.exists():
        raise ValueError("resume requires the original prospective manifest")
    if not args.resume and manifest_file.exists():
        raise FileExistsError(f"choose a fresh manifest path: {manifest_file}")
    if "linear_matched_filter" in args.arms or "linear_matched_history" in args.arms:
        from experiments import maze_linear_history as H
        if "linear_matched_filter" in args.arms:
            from experiments import maze_filter_control as F
            filter_policy = H.fit_ridge(*F.collect(dev, M.SCENT_RADIUS, FILTER_ALPHA))
        if "linear_matched_history" in args.arms:
            history_policy = H.fit_ridge(*H.collect(dev, M.SCENT_RADIUS, ARMS["linear_matched_history"]["history"]))
    if args.decoder == "dev_ridge" and any(ARMS[arm]["kind"] == "substrate" for arm in args.arms):
        substrate_policy, calibration = calibrate_substrate_decoder(dev)
        if args.split != "dev" and not calibration["calibrated"]:
            raise ValueError("decoder did not beat the training-majority control on development folds")

    plan = {"schema": maze_receipts.SCHEMA, "protocol": PROTOCOL, "split": args.split,
            "arms": {name: ARMS[name] for name in args.arms},
            "layouts": {layout.layout_id: {"sha256": layout.sha256, "size": layout.size} for layout in layouts},
            "seeds": sorted(args.seeds), "max_decisions": args.max_decisions,
            "decoder": args.decoder, "decoder_calibration": calibration, "scent_radius": M.SCENT_RADIUS,
            "source_hashes": source_hashes(), "environment": environment_fingerprint(), "supersedes": supersedes}
    if args.resume:
        if read(manifest_file) != plan:
            raise ValueError("resume manifest differs in protocol, factors, source, configuration or environment")
        previous = maze_receipts.read_rows(args.output) if args.output.exists() else []
        recorded = maze_receipts.verify_rows(plan, previous, complete=False)
    else:
        write(manifest_file, plan)
        previous, recorded = [], set()
    failed = sum(row["status"] == "error" for row in previous)
    with args.output.open("a" if args.resume else "x", encoding="utf-8") as out:
        for name in args.arms:
            for layout in layouts:
                for seed in args.seeds:
                    key = (name, layout.layout_id, seed)
                    if key in recorded:
                        continue
                    identity = maze_receipts.factors(plan, *key)
                    try:
                        episode = run_episode(name, ARMS[name], layout, seed, bfs_policy,
                            max_decisions=args.max_decisions, filter_policy=filter_policy,
                            history_policy=history_policy, substrate_policy=substrate_policy)
                        row = {**episode, **identity, "status": "complete"}
                    except (ArithmeticError, RuntimeError, ValueError) as exc:
                        row = {**identity, "record_type": "maze_episode", "status": "error",
                               "error": f"{type(exc).__name__}: {exc}"}
                        failed += 1
                    out.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
                    out.flush()
                    os.fsync(out.fileno())
                    print(name, layout.layout_id, seed, row["status"], row.get("decisions"), flush=True)
    print(f"Wrote {args.output} with {manifest_file.name}; error episodes: {failed}")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
