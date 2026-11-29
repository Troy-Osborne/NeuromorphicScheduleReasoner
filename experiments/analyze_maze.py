"""Analysis of the maze benchmark (docs/maze_benchmark_spec_v2.md, section 6 claim rule).

Usage (no torch needed):
    python experiments/analyze_maze.py experiments/results/maze_v2_held.jsonl

For a planned run, pass --manifest plan.json. Before collecting episodes, declare the
benchmark's full factorial grid in JSON, for example:
    {"arms": ["random", "oracle_bfs"], "layout_ids": ["L"], "seeds": [0, 1]}
The three lists specify the exact expected coverage; their order is immaterial.

Reports, per arm: success rate, mean decisions among successes, collisions per episode, no-action rate.
For each substrate arm: paired difference in success against each linear matched control, matched on
(layout_id, seed). Intervals are bootstrap 95% over LAYOUTS (the unit of generalisation), resampling layouts with
their seeds kept together. A substrate arm claims a contribution only if both differences have intervals above zero.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments import maze_receipts
from experiments.experiment_batch import read
from maze_env import MAX_DECISIONS

LINEAR_CONTROLS = ("linear_matched_centroid", "linear_matched_bfs", "linear_matched_filter")
HISTORY_CONTROL = "linear_matched_history"
MARGIN = 0.10   # precondition: each linear control clears random by this much (docs/maze_claim_C.md, section 3)
SUBSTRATE_ARMS = ("C1_static_zero", "C2_static_fixedrandom", "C3_growth_zero",
                  "C4_growth_fixedrandom", "C5_growth_inherit_mutated")
BOOTSTRAP = 2000


def load(path: Path) -> list[dict]:
    return maze_receipts.read_rows(path)


def validate_manifest(path: Path, rows: list[dict]) -> dict:
    raw = path.read_bytes()
    plan = read(path)
    if isinstance(plan, dict) and plan.get("schema") == maze_receipts.SCHEMA:
        maze_receipts.verify_rows(plan, rows, complete=True)
        return {"mode": "versioned_manifest", "episodes": len(rows), "split": plan["split"],
                "decoder_calibrated": bool((plan.get("decoder_calibration") or {}).get("calibrated")),
                "decision_budget": plan["max_decisions"],
                "layout_sizes": sorted({layout["size"] for layout in plan["layouts"].values()}),
                "manifest_file": path.name, "manifest_sha256": hashlib.sha256(raw).hexdigest()}
    axes = {"arms": str, "layout_ids": str, "seeds": int}
    if not isinstance(plan, dict) or plan.keys() != axes.keys():
        raise ValueError("manifest requires exactly arms, layout_ids and seeds")
    for name, kind in axes.items():
        values = plan[name]
        if not isinstance(values, list) or not values:
            raise ValueError(f"manifest {name} must be a nonempty list")
        if any(type(v) is not kind or (kind is str and not v.strip()) for v in values):
            raise ValueError(f"invalid value in manifest {name}")
        if len(values) != len(set(values)):
            raise ValueError(f"duplicate value in manifest {name}")

    expected = {(arm, layout, seed) for arm in plan["arms"]
                for layout in plan["layout_ids"] for seed in plan["seeds"]}
    observed = set()
    for i, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or not isinstance(row.get("arm"), str)
                or not isinstance(row.get("layout_id"), str) or type(row.get("seed")) is not int):
            raise ValueError(f"invalid episode key in record {i}")
        key = (row["arm"], row["layout_id"], row["seed"])
        if key in observed:
            raise ValueError(f"duplicate episode {key!r}")
        observed.add(key)
    if expected != observed:
        missing, extra = expected - observed, observed - expected
        details = [f"{len(keys)} {label} (e.g. {min(keys)!r})"
                   for label, keys in (("missing", missing), ("unexpected", extra)) if keys]
        raise ValueError("manifest coverage mismatch: " + ", ".join(details))
    return {"mode": "planned", "episodes": len(expected), "manifest_file": path.name,
            "manifest_sha256": hashlib.sha256(raw).hexdigest()}



def validate_observed_provenance(rows):
    shared = {}
    per_layout = {}
    per_arm = {}
    for row in rows:
        for key in ("protocol", "split", "source_hashes", "environment"):
            value = row.get(key)
            if shared.setdefault(key, value) != value:
                raise ValueError(f"mixed maze {key}")
        layout = row["layout_id"]
        fingerprint = row.get("layout_sha256")
        if per_layout.setdefault(layout, fingerprint) != fingerprint:
            raise ValueError(f"layout fingerprint mismatch for {layout}")
        arm = row["arm"]
        config_id = (row.get("config_hash"), row.get("config"))
        if per_arm.setdefault(arm, config_id) != config_id:
            raise ValueError(f"mixed maze configuration for {arm}")


def per_arm(rows: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    by_arm = collections.defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    for arm, rs in by_arm.items():
        n = len(rs)
        succ = [r for r in rs if r["success"]]
        out[arm] = {
            "episodes": n,
            "success_rate": len(succ) / n,
            "mean_decisions_on_success": (sum(r["decisions"] for r in succ) / len(succ)) if succ else None,
            "collisions_per_episode": sum(r["collisions"] for r in rs) / n,
            "no_action_rate": sum(r["no_action_count"] for r in rs) / max(1, sum(r["decisions"] for r in rs)),
        }
    return out


def indexed_successes(rows: list[dict], arm: str) -> dict:
    successes = {}
    for row in rows:
        if row["arm"] != arm:
            continue
        key = (row["layout_id"], row["seed"])
        if key in successes:
            raise ValueError(f"duplicate (layout_id, seed) for {arm}: {key!r}")
        successes[key] = float(row["success"])
    return successes


def paired_diff_ci(rows: list[dict], arm: str, control: str, rng: random.Random) -> dict | None:
    a = indexed_successes(rows, arm)
    c = indexed_successes(rows, control)
    if not a or not c:
        return None
    if a.keys() != c.keys():
        raise ValueError(
            f"unmatched (layout_id, seed) coverage for {arm} vs {control}: "
            f"{len(a.keys() - c.keys())} only in {arm}, {len(c.keys() - a.keys())} only in {control}"
        )
    keys = a.keys()
    diffs = [a[k] - c[k] for k in keys]
    point = sum(diffs) / len(diffs)
    by_layout = collections.defaultdict(list)
    for k in keys:
        by_layout[k[0]].append(a[k] - c[k])
    layouts = sorted(by_layout)
    boots = []
    for _ in range(BOOTSTRAP):
        sample = [rng.choice(layouts) for _ in layouts]
        vals = [d for lay in sample for d in by_layout[lay]]
        boots.append(sum(vals) / len(vals))
    boots.sort()
    lo = boots[int(0.025 * BOOTSTRAP)]
    hi = boots[int(0.975 * BOOTSTRAP) - 1]
    return {"pairs": len(keys), "layouts": len(layouts), "difference": point,
            "ci95_over_layouts": [lo, hi], "excludes_zero": (lo > 0.0 or hi < 0.0)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("path", type=Path)
    p.add_argument("--manifest", type=Path, help="prospective maze manifest")
    p.add_argument("--output", type=Path, help="write the analysis to a fresh path")
    args = p.parse_args(argv)
    coverage = {"mode": "observed_only"}
    try:
        rows = load(args.path)
        adjacent = maze_receipts.manifest_path(args.path)
        manifest = args.manifest or (adjacent if adjacent.is_file() else None)
        if manifest is not None:
            coverage = validate_manifest(manifest, rows)
        if any(row.get("protocol") == "maze_benchmark_v3" for row in rows):
            if coverage["mode"] != "versioned_manifest":
                raise ValueError("maze v3 requires its versioned prospective manifest")
        if not rows:
            raise ValueError("no maze episodes")
        validate_observed_provenance(rows)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        p.error(str(exc))
    controls = (*LINEAR_CONTROLS, HISTORY_CONTROL) if coverage["mode"] == "versioned_manifest" else LINEAR_CONTROLS
    eligible = (coverage["mode"] == "versioned_manifest" and coverage["split"] == "fresh"
                and coverage["decoder_calibrated"] and coverage["decision_budget"] == MAX_DECISIONS)
    # Validate observed arms before reporting descriptive statistics or verdicts.
    reference = None
    for arm in sorted({row["arm"] for row in rows}):
        try:
            keys = indexed_successes(rows, arm).keys()
        except ValueError as exc:
            p.error(str(exc))
        if reference is None:
            reference = (arm, keys)
        elif keys != reference[1]:
            p.error(f"unmatched (layout_id, seed) coverage for {arm} vs {reference[0]}")
    stats = per_arm(rows)
    rng = random.Random(0)
    print(f"{'arm':28s} {'n':>5s} {'success':>8s} {'dec|succ':>9s} {'coll/ep':>8s} {'no_act':>7s}")
    for arm in sorted(stats):
        s = stats[arm]
        dec = "-" if s["mean_decisions_on_success"] is None else f"{s['mean_decisions_on_success']:.1f}"
        print(f"{arm:28s} {s['episodes']:5d} {s['success_rate']:8.3f} {dec:>9s} "
              f"{s['collisions_per_episode']:8.2f} {s['no_action_rate']:7.3f}")
    print("\nPrecondition: each linear control minus random >= MARGIN with layout-bootstrap interval above zero:")
    precondition_ok = True
    margin_checks = {}
    for control in controls:
        if control not in stats or "random" not in stats:
            precondition_ok = False
            print(f"  {control:26s} missing: precondition cannot be met")
            continue
        res = paired_diff_ci(rows, control, "random", rng)
        if res is None:
            precondition_ok = False
            continue
        ok = res["difference"] >= MARGIN and res["ci95_over_layouts"][0] > 0.0
        precondition_ok = precondition_ok and ok
        margin_checks[control] = {**res, "clears_margin": ok}
        print(f"  {control:26s} vs random diff={res['difference']:+.3f} "
              f"CI={res['ci95_over_layouts'][0]:+.3f}..{res['ci95_over_layouts'][1]:+.3f} "
              f"{'clears' if ok else 'BELOW MARGIN'}")
    print(f"  precondition: {'MET' if precondition_ok else 'NOT MET'}")
    print("\nClaim rule: substrate minus each linear control (paired, bootstrap over layouts):")
    claims = {}
    for arm in SUBSTRATE_ARMS:
        if arm not in stats:
            continue
        for control in controls:
            res = paired_diff_ci(rows, arm, control, rng)
            if res is None:
                continue
            claims[(arm, control)] = res
            print(f"  {arm:26s} vs {control:24s} diff={res['difference']:+.3f} "
                  f"CI={res['ci95_over_layouts'][0]:+.3f}..{res['ci95_over_layouts'][1]:+.3f} "
                  f"{'positive interval' if res['excludes_zero'] and res['difference'] > 0 else 'no positive interval'}")
    verdicts = {}
    for arm in SUBSTRATE_ARMS:
        if not eligible:
            verdicts[arm] = "undecided(verification_scope)"
            continue
        if not precondition_ok:
            verdicts[arm] = "undecided(controls_below_margin)"
            continue
        wins = all(
            claims.get((arm, c)) is not None and claims[(arm, c)]["excludes_zero"]
            and claims[(arm, c)]["difference"] > 0 for c in controls)
        verdicts[arm] = "CLAIM" if wins else "no claim"
    print("\nVerdicts:")
    for arm, v in verdicts.items():
        print(f"  {arm:26s} {v}")
    summary = {"coverage": coverage, "source": args.path.name, "per_arm": stats, "precondition_met": precondition_ok,
               "margin_checks": margin_checks, "verdicts": verdicts,
               "claims": {f"{a} vs {c}": v for (a, c), v in claims.items()}}
    out = args.output or args.path.with_suffix(".analysis.json")
    try:
        with out.open("x" if args.output or coverage["mode"] == "versioned_manifest" else "w",
                      encoding="utf-8") as handle:
            json.dump(summary, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
    except OSError as exc:
        p.error(str(exc))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
