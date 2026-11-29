#!/usr/bin/env python3
"""Per-node fork-gate funnel for diagnosing why growth candidates are rejected.

Run from the repository root. The default matrix is intentionally focused on
four comparisons from the G-action screening analysis, rather than a parameter
search. JSONL contains one row per CON node per developmental tick; a summary
JSON counts the first failing gate and reports candidates and actual forks.

This is instrumentation only: it wraps the existing developmental step and
fork method, does not alter thresholds or consume random numbers, and records
actual substrate measurements alongside each gate decision.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import platform
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_substrate_fixes as T
from symplectic_rf import CASTE_CON, MorphogeneticSubstrate

CONDITIONS: dict[str, dict[str, Any]] = {
    "broadcast_legacy_fan": {
        "routing": "broadcast", "snr_mode": "legacy",
        "strategy": "fan_3_6_9", "inherit": False,
    },
    "broadcast_legacy_fan_inherit": {
        "routing": "broadcast", "snr_mode": "legacy",
        "strategy": "fan_3_6_9_inherit", "inherit": True,
    },
    "anchors_legacy_fan": {
        "routing": "anchors", "snr_mode": "legacy",
        "strategy": "fan_3_6_9", "inherit": False,
    },
    "broadcast_projection_input_fan": {
        "routing": "broadcast", "snr_mode": "projection_input",
        "strategy": "fan_3_6_9", "inherit": False,
    },
    "anchors_projection_input_fan": {
        "routing": "anchors", "snr_mode": "projection_input",
        "strategy": "fan_3_6_9", "inherit": False,
    },
    "broadcast_input_fan": {
        "routing": "broadcast", "snr_mode": "input",
        "strategy": "fan_3_6_9", "inherit": False,
    },
}
STRATEGIES = {
    "fan_3_6_9": (3.0, 6.0, 9.0),
    "fan_3_6_9_inherit": (3.0, 6.0, 9.0),
}


def _hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _scalar(tensor: torch.Tensor, index: int) -> float:
    return float(tensor[index].detach().cpu().item())


# Ordered first-failure funnel. Earlier entries take precedence. Keys are row fields.
GATE_FUNNEL = (
    ("alive", "NOT_ALIVE"),
    ("refractory_ok", "REFRACTORY"),
    ("frequency_cap_pass", "FORK_FREQUENCY_CAP"),
    ("shape_ok", "ONSET_OR_SHAPE"),
    ("snr_pass", "SNR"),
    ("sensory_plv_pass", "SENSORY_PLV"),
    ("previous_activity_pass", "PREVIOUS_ACTIVITY"),
    ("confidence_trend_pass", "CONFIDENCE_TREND"),
    ("age_pass", "AGE_WARMUP"),
    ("energy_pass", "ENERGY"),
)

CONJUNCT_FIELDS = tuple(key for key, _ in GATE_FUNNEL) + ("fork_candidate",)


def first_failure_name(row: dict[str, Any]) -> str | None:
    """Name of the earliest gate in GATE_FUNNEL that the row fails, or None if all pass."""
    for key, name in GATE_FUNNEL:
        if not bool(row[key]):
            return name
    return None


def conjunct_stats(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Independent pass counts per conjunct, with explicit denominators (rows that report the field)."""
    stats: dict[str, dict[str, Any]] = {}
    for name in CONJUNCT_FIELDS:
        values = [bool(r[name]) for r in rows if name in r]
        denominator = len(values)
        passes = sum(values)
        stats[name] = {
            "passes": passes,
            "failures": denominator - passes,
            "denominator": denominator,
            "pass_fraction": (passes / denominator) if denominator else None,
        }
    return stats


def instrument_fork_gate(substrate: MorphogeneticSubstrate) -> None:
    """Adapt the actual engine trace to per-node rows; never reconstruct gates."""
    if substrate.capture_fork_gate:
        raise ValueError("fork-gate instrumentation already enabled")
    substrate.capture_fork_gate = True
    substrate.fork_gate_rows = []
    substrate.fork_events_this_tick = []
    original_step = substrate.step_metabolism_and_rewrites
    occupants = {i: f"{i}@{substrate.dev_tick_count}"
                 for i in torch.where(substrate.caste == CASTE_CON)[0].tolist()}

    def diagnostic_step(local_error, reward_rebate, gamma_explore=0.2):
        result = original_step(local_error, reward_rebate, gamma_explore)
        trace = substrate._last_fork_gate
        state, metrics = trace["state"], trace["metrics"]
        tick = trace["developmental_tick"]
        slots = torch.where(state["caste"] == CASTE_CON)[0].tolist()
        decision_ids = {slot: occupants.setdefault(slot, f"{slot}@{tick - 1}") for slot in slots}
        events = []
        for event in trace["events"]:
            source, target = event["source"], event["target"]
            child = f"{target}@{tick}"
            events.append({**event, "parent_lineage_id": decision_ids[source], "child_lineage_id": child})
            occupants[target] = child
        killed = [{"slot": slot, "lineage_id": occupants.pop(slot, None)} for slot in trace["killed"]]
        substrate.fork_lifecycle_this_tick = {
            "developmental_tick": tick,
            "ranked_lineages": [decision_ids[slot] for slot in trace["ranked"]],
            "forks": events,
            "killed": killed,
        }
        if len(events) != result[2] or int(state["gate_pass"].sum()) != result[1]:
            raise AssertionError("engine/trace count disagreement")
        by_source = {}
        for event in events:
            if not bool(state["fork_candidate"][event["source"]]):
                raise AssertionError("fork source absent from candidate mask")
            by_source.setdefault(event["source"], []).append(event)
        rows = []
        for idx in slots:
            row = {key: bool(state[key][idx]) for key in CONJUNCT_FIELDS}
            first = first_failure_name(row)
            if (first is None) != row["fork_candidate"]:
                raise AssertionError("candidate/funnel disagreement")
            children = by_source.get(idx, [])
            if children:
                outcome = "FORKED"
            elif not row["fork_candidate"]:
                outcome = first or "GATE_REJECTED"
            elif trace["free_slots"] == 0:
                outcome = "NO_FREE_NODE_SLOT"
            elif trace["max_forks"] == 0:
                outcome = "FORKS_DISABLED"
            elif result[2] >= trace["max_forks"]:
                outcome = "PER_TICK_FORK_CAP_REACHED"
            else:
                outcome = "CANDIDATE_NOT_SELECTED_OR_BUDGET_INTERACTION"
            rows.append(dict(row, developmental_tick=tick, node=idx, lineage_id=decision_ids[idx],
                carrier_hz=float(state["omega"][idx])*1000/(2*math.pi),
                refractory_ticks=int(state["refractory_ticks"][idx]), onset_mode=substrate.onset_mode,
                onset_confirmed=bool(state["onset_confirmed"][idx]), onset_z=_scalar(metrics["onset_z"],idx),
                snr=_scalar(metrics["snr"],idx), snr_threshold=trace["snr_threshold"],
                sensory_plv=_scalar(metrics["sensory_plv"],idx), sensory_plv_threshold=.65,
                previous_activity=_scalar(metrics["prev"],idx), previous_activity_threshold=.15,
                confidence_trend=_scalar(metrics["conf_trend"],idx), age_ticks=int(state["age"][idx]),
                age_threshold=substrate.node_warmup_ticks, energy_at_gate=_scalar(state["energy"],idx),
                energy_threshold=1.5, gate_pass=bool(state["gate_pass"][idx]),
                first_failed_gate=first, outcome=outcome, fork_events=children,
                offspring_count=len(children), free_slots_at_tick_start=trace["free_slots"],
                max_forks_per_tick=trace["max_forks"], forks_created_this_tick=result[2],
                schema_version=3))
        if sum(r["offspring_count"] for r in rows) != result[2]:
            raise AssertionError("row/engine offspring count disagreement")
        substrate.fork_gate_rows = rows
        substrate.fork_events_this_tick = events
        return result

    substrate.step_metabolism_and_rewrites = diagnostic_step


def count_forks(rows):
    """Count distinct parent node-ticks separately from actual children."""
    return dict(parent_events=sum(bool(r["fork_events"]) for r in rows),
                offspring=sum(len(r["fork_events"]) for r in rows))


def run_condition(name: str, seed: int, pre_ticks: int, post_ticks: int,
                  reward_rebate: float, torch_threads: int, phase_policy: str = "continuous",
                  snr_threshold: float = 3.0, *,
                  substrate_factory=MorphogeneticSubstrate) -> tuple[dict, list[dict]]:
    if phase_policy not in ("continuous", "abrupt"):
        raise ValueError("unknown phase policy")
    condition = CONDITIONS[name]
    torch.manual_seed(seed)
    torch.set_num_threads(torch_threads)
    config = dict(
        T.CFG,
        onset_mode="zgate",
        input_routing=condition["routing"],
        snr_mode=condition["snr_mode"],
        growth_snr_threshold=snr_threshold,
        fork_offsets_hz=STRATEGIES[condition["strategy"]],
        max_forks_per_tick=4,
        onset_inherit_baseline=condition["inherit"],
    )
    substrate = substrate_factory(config)
    with contextlib.redirect_stdout(None):
        substrate.instantiate_macro_clones(3, 8)
    instrument_fork_gate(substrate)

    all_rows: list[dict] = []
    lifecycle = []
    total_forks = 0
    total_gate_pass = 0
    phase = 0.0
    for tick in range(pre_ticks + post_ticks):
        frequency = 45.0 if tick < pre_ticks else 54.0
        for sample in range(substrate.steps_per_dev_tick):
            time_s = (tick * substrate.steps_per_dev_tick + sample) * substrate.dt
            drive = 0.85 * math.sin(phase if phase_policy == "continuous" else 2.0 * math.pi * frequency * time_s)
            phase = (phase + 2.0 * math.pi * frequency * substrate.dt) % (2.0 * math.pi)
            substrate.step_oscillators(drive)
        local_error = substrate._err_accum / max(1, substrate._err_count)
        with contextlib.redirect_stdout(None):
            _, gate_pass, tick_forks = substrate.step_metabolism_and_rewrites(
                local_error, reward_rebate=reward_rebate)
        substrate._err_accum.zero_()
        substrate._err_count = 0
        lifecycle.append(substrate.fork_lifecycle_this_tick)
        total_forks += int(tick_forks)
        total_gate_pass += int(gate_pass)
        for row in substrate.fork_gate_rows:
            all_rows.append({
                "record_type": "fork_gate_node_tick",
                "condition": name,
                "seed": int(seed),
                "routing": condition["routing"],
                "snr_mode": condition["snr_mode"],
                "strategy": condition["strategy"],
                "phase_policy": phase_policy,
                **row,
            })

    summary = {
        "record_type": "fork_gate_condition_summary",
        "condition": name,
        "seed": int(seed),
        "routing": condition["routing"],
        "snr_mode": condition["snr_mode"],
        "strategy": condition["strategy"],
        "onset_inherit_baseline": bool(condition["inherit"]),
        "pre_ticks": int(pre_ticks),
        "post_ticks": int(post_ticks),
        "total_forks_created": total_forks,
        "parent_events": count_forks(all_rows)["parent_events"],
        "phase_policy": phase_policy, "snr_threshold": snr_threshold,
        "schema_version": 3,
        "total_gate_pass_node_ticks": total_gate_pass,
        "node_tick_rows": len(all_rows),
        "lifecycle": lifecycle,
        "first_failed_gate_counts": dict(Counter(
            row["first_failed_gate"] or "ALL_GATES_PASSED" for row in all_rows)),
        "outcome_counts": dict(Counter(row["outcome"] for row in all_rows)),
        "mean_gate_values": {
            key: (sum(float(row[key]) for row in all_rows) / len(all_rows)) if all_rows else None
            for key in ("onset_z", "snr", "sensory_plv", "previous_activity",
                        "confidence_trend", "energy_at_gate")
        },
        "software": {"python_version": platform.python_version(), "torch_version": str(torch.__version__)},
    }
    return summary, all_rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("experiments/results/fork_gate_diagnostic_v3.jsonl"))
    parser.add_argument("--summary", type=Path, default=None)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0], help="Use e.g. 0 1 2 for a screening batch")
    parser.add_argument("--conditions", nargs="+", choices=tuple(CONDITIONS), default=[k for k in CONDITIONS if CONDITIONS[k]["snr_mode"] != "projection_input"])
    parser.add_argument("--pre-ticks", type=int, default=35)
    parser.add_argument("--post-ticks", type=int, default=110)
    parser.add_argument("--reward-rebate", type=float, default=0.5)
    parser.add_argument("--torch-threads", type=int, default=1)
    parser.add_argument("--phase-policy", choices=("continuous", "abrupt"), default="continuous")
    parser.add_argument("--snr-threshold", type=float, default=3.0)
    args = parser.parse_args(argv)
    if not args.seeds or args.pre_ticks < 1 or args.post_ticks < 1:
        parser.error("at least one seed and positive pre/post tick counts are required")
    if args.torch_threads < 1:
        parser.error("torch-threads must be >= 1")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary_path = args.summary or args.output.with_name(args.output.stem + ".summary.json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    if args.output.resolve() == summary_path.resolve() or args.output.exists() or summary_path.exists():
        parser.error("choose two fresh, distinct output paths")
    if len(set(args.seeds)) != len(args.seeds) or len(set(args.conditions)) != len(args.conditions):
        parser.error("duplicate conditions or seeds")
    summaries = []
    total = len(args.seeds) * len(args.conditions)
    print(f"Fork-gate diagnostic: {total} run(s); per-node JSONL={args.output}")
    with args.output.open("x", encoding="utf-8") as out:
        for name in args.conditions:
            for seed in args.seeds:
                summary, rows = run_condition(
                    name, seed, args.pre_ticks, args.post_ticks,
                    args.reward_rebate, args.torch_threads, args.phase_policy, args.snr_threshold)
                summaries.append(summary)
                for row in rows:
                    out.write(json.dumps(row, sort_keys=True) + "\n")
                out.flush()
                print(f"{name:32s} seed={seed:3d} forks={summary['total_forks_created']:4d} "
                      f"gate_pass_node_ticks={summary['total_gate_pass_node_ticks']:5d} "
                      f"first_fail={summary['first_failed_gate_counts']}")

    result = {
        "schema_version": 3,
        "record_type": "fork_gate_diagnostic_summary",
        "runs_requested": total,
        "runs_completed": len(summaries),
        "source_hashes": {
            "symplectic_rf.py": _hash_file(ROOT / "symplectic_rf.py"),
            "fork_gate_diagnostic.py": _hash_file(Path(__file__)),
        },
        "conditions": summaries,
    }
    with summary_path.open("x", encoding="utf-8") as summary_file:
        json.dump(result, summary_file, indent=2, sort_keys=True, allow_nan=False)
        summary_file.write("\n")
    print(f"Detailed records: {args.output}")
    print(f"Summary:          {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
